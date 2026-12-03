import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    CandidateAccessSession,
    ConsentDecision,
    ConsentNotice,
    InterviewConsent,
    InterviewInvitation,
    InterviewSession,
    InvitationAuditEvent,
    InvitationStatus,
    NotificationOutbox,
    NotificationStatus,
    Organization,
)

CANDIDATE_COOKIE = "hireflow_candidate_session"
TERMINAL_INVITATION_STATES = {
    InvitationStatus.accepted,
    InvitationStatus.declined,
    InvitationStatus.revoked,
    InvitationStatus.expired,
}


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_secret() -> str:
    return secrets.token_urlsafe(32)


def is_expired(value: datetime, now: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value <= now


def normalize_email(email: str) -> str:
    local, domain = email.strip().rsplit("@", 1)
    return f"{local}@{domain.casefold()}"


def mask_email(email: str) -> str:
    local, domain = email.split("@", 1)
    shown = local[:1]
    return f"{shown}{'*' * max(3, len(local) - 1)}@{domain}"


def active_consent_for_invitation(invitation: InterviewInvitation) -> InterviewConsent | None:
    matching = [
        consent
        for consent in invitation.session.consents
        if consent.invitation_id == invitation.id
    ]
    if not matching:
        return None
    latest = max(matching, key=lambda item: (item.consented_at, item.id))
    if latest.decision != ConsentDecision.accepted or latest.revoked_at is not None:
        return None
    return latest


def revoke_access_sessions(invitation: InterviewInvitation, now: datetime) -> None:
    for access in invitation.access_sessions:
        if access.revoked_at is None:
            access.revoked_at = now


def record_event(
    db: Session,
    invitation: InterviewInvitation,
    event_type: str,
    *,
    actor_source: str,
    actor_id: str | None,
    request_id: str | None,
) -> None:
    db.add(
        InvitationAuditEvent(
            organization_id=invitation.organization_id,
            invitation_id=invitation.id,
            event_type=event_type,
            actor_source=actor_source,
            actor_id=actor_id,
            request_id=request_id,
            notice_version=invitation.consent_notice.version,
            notice_checksum=invitation.consent_notice.content_checksum,
        )
    )


def invitation_response(invitation: InterviewInvitation, *, raw_token: str | None = None) -> dict:
    outbox = max(invitation.notifications, key=lambda item: item.created_at, default=None)
    settings = get_settings()
    return {
        "id": invitation.id,
        "status": invitation.status.value,
        "destination_email_masked": mask_email(invitation.destination_email_normalized),
        "consent_notice_version": invitation.consent_notice.version,
        "expires_at": invitation.expires_at,
        "redeemed_at": invitation.redeemed_at,
        "invitation_accepted_at": invitation.invitation_accepted_at,
        "invitation_declined_at": invitation.invitation_declined_at,
        "revoked_at": invitation.revoked_at,
        "created_at": invitation.created_at,
        "notification_status": outbox.status.value if outbox else "not_queued",
        "invitation_url": (
            f"{settings.frontend_base_url.rstrip('/')}/join#token={raw_token}"
            if raw_token
            else None
        ),
    }


def create_invitation(
    db: Session,
    *,
    session: InterviewSession,
    actor_id: str,
    delivery_email: str,
    expires_in_hours: int,
    notice_version: str,
    request_id: str | None = None,
) -> tuple[InterviewInvitation, str]:
    locked_session = db.scalar(
        select(InterviewSession)
        .where(InterviewSession.id == session.id)
        .with_for_update()
    )
    if locked_session is None:
        raise HTTPException(status_code=404, detail="Interview session not found")
    session = locked_session
    notice = db.scalar(
        select(ConsentNotice).where(
            ConsentNotice.version == notice_version,
            ConsentNotice.retired_at.is_(None),
        )
    )
    if notice is None:
        raise HTTPException(status_code=422, detail="Consent notice version is unavailable")
    now = datetime.now(UTC)
    replaceable = db.scalars(
        select(InterviewInvitation)
        .where(
            InterviewInvitation.session_id == session.id,
            InterviewInvitation.status.in_(
                [InvitationStatus.pending, InvitationStatus.redeemed]
            ),
        )
        .with_for_update()
    ).all()
    for existing in replaceable:
        existing.status = InvitationStatus.revoked
        existing.revoked_at = now
        existing.revoked_by = actor_id
        existing.revocation_reason = "Replaced by a newer invitation"
        revoke_access_sessions(existing, now)
        record_event(
            db,
            existing,
            "invitation_reissued",
            actor_source="recruiter",
            actor_id=actor_id,
            request_id=request_id,
        )
    raw_token = new_secret()
    normalized = normalize_email(delivery_email)
    invitation = InterviewInvitation(
        organization_id=session.organization_id,
        session_id=session.id,
        candidate_id=session.candidate_id,
        consent_notice_id=notice.id,
        token_digest=token_digest(raw_token),
        destination_email_normalized=normalized,
        destination_email_hash=token_digest(normalized),
        status=InvitationStatus.pending,
        expires_at=now + timedelta(hours=expires_in_hours),
        created_by=actor_id,
    )
    db.add(invitation)
    db.flush()
    db.add(
        NotificationOutbox(
            organization_id=session.organization_id,
            invitation_id=invitation.id,
            destination_email=normalized,
            template_name="candidate_interview_invitation",
            safe_payload={"invitation_id": invitation.id, "session_stage": session.stage},
            status=NotificationStatus.queued,
            attempt_count=0,
        )
    )
    record_event(
        db,
        invitation,
        "invitation_created",
        actor_source="recruiter",
        actor_id=actor_id,
        request_id=request_id,
    )
    db.commit()
    db.refresh(invitation)
    return invitation, raw_token


@dataclass(frozen=True)
class CandidatePrincipal:
    access: CandidateAccessSession
    invitation: InterviewInvitation


def redeem_invitation(
    db: Session, raw_token: str, *, request_id: str | None = None
) -> tuple[CandidateAccessSession, str, str]:
    now = datetime.now(UTC)
    invitation = db.scalar(
        select(InterviewInvitation)
        .where(InterviewInvitation.token_digest == token_digest(raw_token))
        .with_for_update()
    )
    if invitation is None or invitation.status != InvitationStatus.pending:
        raise HTTPException(status_code=410, detail="Invitation is unavailable")
    if is_expired(invitation.expires_at, now):
        invitation.status = InvitationStatus.expired
        db.commit()
        raise HTTPException(status_code=410, detail="Invitation is unavailable")
    session_token = new_secret()
    csrf_token = new_secret()
    settings = get_settings()
    access = CandidateAccessSession(
        invitation_id=invitation.id,
        session_token_digest=token_digest(session_token),
        csrf_token_digest=token_digest(csrf_token),
        expires_at=now + timedelta(minutes=settings.candidate_session_expire_minutes),
    )
    invitation.status = InvitationStatus.redeemed
    invitation.redeemed_at = now
    db.add(access)
    record_event(
        db,
        invitation,
        "invitation_redeemed",
        actor_source="candidate",
        actor_id=None,
        request_id=request_id,
    )
    db.commit()
    db.refresh(access)
    return access, session_token, csrf_token


def candidate_principal(db: Session, session_token: str | None) -> CandidatePrincipal:
    if not session_token:
        raise HTTPException(status_code=401, detail="Candidate access is unavailable")
    now = datetime.now(UTC)
    access = db.scalar(
        select(CandidateAccessSession).where(
            CandidateAccessSession.session_token_digest == token_digest(session_token)
        )
    )
    if access is None or access.revoked_at is not None or is_expired(access.expires_at, now):
        raise HTTPException(status_code=401, detail="Candidate access is unavailable")
    if access.invitation.status in {InvitationStatus.revoked, InvitationStatus.expired}:
        raise HTTPException(status_code=401, detail="Candidate access is unavailable")
    access.last_used_at = now
    db.commit()
    return CandidatePrincipal(access=access, invitation=access.invitation)


def verify_csrf(principal: CandidatePrincipal, csrf_token: str | None) -> None:
    if not csrf_token or not secrets.compare_digest(
        principal.access.csrf_token_digest, token_digest(csrf_token)
    ):
        raise HTTPException(status_code=403, detail="Invalid candidate request token")


def organization_name(db: Session, invitation: InterviewInvitation) -> str:
    organization = db.get(Organization, invitation.organization_id)
    return organization.name if organization else "Hiring organization"
