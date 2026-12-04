import re
import smtplib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    InvitationStatus,
    NotificationOutbox,
    NotificationStatus,
)

_TOKEN_PATTERN = re.compile(r"(#token=|token=)[^\s&]+", re.IGNORECASE)


@dataclass(frozen=True)
class InvitationMessage:
    destination_email: str
    invitation_url: str
    organization_name: str
    job_title: str


class InvitationNotificationProvider(Protocol):
    """Provider-neutral delivery contract; implementations must not log message secrets."""

    def send(self, message: InvitationMessage) -> str:
        """Deliver an invitation and return a provider message identifier."""
        ...


class NotificationDeliveryError(RuntimeError):
    def __init__(self, message: str, *, permanent: bool = False) -> None:
        super().__init__(message)
        self.permanent = permanent


def sanitize_smtp_error(exc: Exception, *, secrets: tuple[str, ...] = ()) -> str:
    text = str(exc) or type(exc).__name__
    text = _TOKEN_PATTERN.sub(r"\1[REDACTED]", text)
    for secret in secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return text[:500]


class SMTPInvitationProvider:
    """Concrete SMTP provider using Python's built-in smtplib."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str = "",
        password: str = "",
        from_email: str = "noreply@hireflow.local",
        use_tls: bool = True,
        timeout_seconds: int = 15,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.from_email = from_email
        self.use_tls = use_tls
        self.timeout_seconds = timeout_seconds

    def send(self, message: InvitationMessage) -> str:
        if not self.host.strip():
            raise NotificationDeliveryError("SMTP host is not configured", permanent=True)
        msg_id = f"<{uuid.uuid4()}@hireflow.local>"
        email = EmailMessage()
        email["Subject"] = (
            f"Interview Invitation: {message.job_title} ({message.organization_name})"
        )
        email["From"] = self.from_email
        email["To"] = message.destination_email
        email["Message-ID"] = msg_id
        email.set_content(
            f"You have been invited by {message.organization_name} to an interview for "
            f"{message.job_title}.\n\nOpen your invitation link:\n{message.invitation_url}\n"
        )
        try:
            with smtplib.SMTP(self.host, self.port, timeout=self.timeout_seconds) as client:
                if self.use_tls:
                    client.starttls()
                if self.username and self.password:
                    client.login(self.username, self.password)
                client.send_message(email)
            return msg_id
        except smtplib.SMTPResponseException as exc:
            permanent = 500 <= exc.smtp_code < 600
            safe = sanitize_smtp_error(
                exc, secrets=(self.password, self.username, message.invitation_url)
            )
            raise NotificationDeliveryError(
                f"SMTP error {exc.smtp_code}: {safe}", permanent=permanent
            ) from exc
        except (smtplib.SMTPException, OSError) as exc:
            safe = sanitize_smtp_error(
                exc, secrets=(self.password, self.username, message.invitation_url)
            )
            raise NotificationDeliveryError(
                f"SMTP transport error: {safe}", permanent=False
            ) from exc


def dispatch_outbox_notification(
    db: Session,
    *,
    outbox_id: str,
    organization_id: str,
    invitation_url: str,
    provider: InvitationNotificationProvider | None = None,
) -> dict[str, str]:
    settings = get_settings()
    outbox = db.scalar(
        select(NotificationOutbox)
        .where(
            NotificationOutbox.id == outbox_id,
            NotificationOutbox.organization_id == organization_id,
        )
        .with_for_update()
    )
    if outbox is None:
        return {"status": "not_found", "outbox_id": outbox_id}

    if outbox.status == NotificationStatus.sent:
        return {"status": "already_sent", "outbox_id": outbox_id}

    now = datetime.now(UTC)
    if outbox.status == NotificationStatus.queued and outbox.processed_at is not None:
        lease_until = outbox.processed_at
        if lease_until.tzinfo is None:
            lease_until = lease_until.replace(tzinfo=UTC)
        if lease_until > now:
            return {"status": "already_claimed", "outbox_id": outbox_id}

    invitation = outbox.invitation
    expires_at = invitation.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if invitation.status in {
        InvitationStatus.revoked,
        InvitationStatus.declined,
        InvitationStatus.expired,
    } or expires_at <= now:
        outbox.status = NotificationStatus.failed
        outbox.last_error = "Invitation is no longer active"
        outbox.processed_at = now
        db.commit()
        return {"status": "skipped_inactive", "outbox_id": outbox_id}

    if outbox.attempt_count >= settings.notification_max_attempts:
        outbox.status = NotificationStatus.failed
        outbox.last_error = outbox.last_error or "Maximum delivery attempts reached"
        outbox.processed_at = now
        db.commit()
        return {"status": "max_attempts_reached", "outbox_id": outbox_id}

    # Claim persistent lease and release DB lock before network I/O
    outbox.attempt_count += 1
    outbox.processed_at = now + timedelta(seconds=120)
    db.commit()

    active_provider = provider or SMTPInvitationProvider(
        host=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username,
        password=settings.smtp_password,
        from_email=settings.smtp_from_email,
        use_tls=settings.smtp_use_tls,
        timeout_seconds=settings.smtp_timeout_seconds,
    )
    from backend.app.invitations.service import organization_name

    session = invitation.session
    msg = InvitationMessage(
        destination_email=outbox.destination_email,
        invitation_url=invitation_url,
        organization_name=organization_name(db, invitation),
        job_title=session.job.title if session.job else session.stage,
    )
    try:
        message_id = active_provider.send(msg)
    except NotificationDeliveryError as exc:
        outbox.last_error = sanitize_smtp_error(exc, secrets=(invitation_url,))
        if exc.permanent or outbox.attempt_count >= settings.notification_max_attempts:
            outbox.status = NotificationStatus.failed
            outbox.processed_at = datetime.now(UTC)
        else:
            outbox.processed_at = None
        db.commit()
        raise

    outbox.status = NotificationStatus.sent
    outbox.last_error = None
    outbox.processed_at = datetime.now(UTC)
    db.commit()
    return {"status": "sent", "outbox_id": outbox_id, "message_id": message_id}
