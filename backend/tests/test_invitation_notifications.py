import smtplib
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from backend.app.db.models import (
    ConsentNotice,
    InvitationStatus,
    NotificationOutbox,
    NotificationStatus,
)
from backend.app.invitations.notifications import (
    NotificationDeliveryError,
    SMTPInvitationProvider,
    dispatch_outbox_notification,
)
from backend.tests.test_interviews import _foundation, _register


def _create_outbox(client, db, synthetic_pdf, email: str, org_name: str):
    if db.query(ConsentNotice).filter_by(version="interview-processing-v1").first() is None:
        db.add(
            ConsentNotice(
                version="interview-processing-v1",
                title="Interview Consent",
                body="Consent notice body",
                purposes=["audio_recording"],
                content_checksum="0" * 64,
                effective_at=datetime.now(UTC),
            )
        )
        db.commit()
    hdr, me = _register(client, email, org_name)
    job_id, cand_id = _foundation(client, hdr, synthetic_pdf)
    client.post(
        "/api/v1/evaluations", headers=hdr, json={"job_id": job_id, "candidate_id": cand_id}
    )
    sess_res = client.post(
        "/api/v1/interviews",
        headers=hdr,
        json={
            "job_id": job_id,
            "candidate_id": cand_id,
            "stage": "Screen",
            "interviewer_ids": [me["id"]],
        },
    )
    assert sess_res.status_code == 201, sess_res.json()
    sess_id = sess_res.json()["id"]
    res = client.post(
        f"/api/v1/interviews/{sess_id}/invitations",
        headers=hdr,
        json={"delivery_email": "cand-notify@example.com", "expires_in_hours": 24},
    )
    assert res.status_code == 201, res.json()
    inv_id = res.json()["id"]
    join_url = res.json()["invitation_url"]
    outbox = db.query(NotificationOutbox).filter_by(invitation_id=inv_id).one()
    return outbox, join_url


def test_smtp_delivery_success_and_duplicate_idempotency(client, db, synthetic_pdf):
    outbox, join_url = _create_outbox(
        client, db, synthetic_pdf, "smtp-ok@example.com", "SMTP OK Org"
    )
    provider = SMTPInvitationProvider(
        host="smtp.example.test",
        port=587,
        username="mailer",
        password="super-secret-password",
        use_tls=True,
    )
    smtp_instance = MagicMock()
    with patch("backend.app.invitations.notifications.smtplib.SMTP") as mock_smtp:
        mock_smtp.return_value.__enter__.return_value = smtp_instance
        res = dispatch_outbox_notification(
            db,
            outbox_id=outbox.id,
            organization_id=outbox.organization_id,
            invitation_url=join_url,
            provider=provider,
        )
        assert res["status"] == "sent"
        assert smtp_instance.starttls.called
        assert smtp_instance.login.called
        assert smtp_instance.send_message.called

        # Duplicate task execution must not resend
        dup = dispatch_outbox_notification(
            db,
            outbox_id=outbox.id,
            organization_id=outbox.organization_id,
            invitation_url=join_url,
            provider=provider,
        )
        assert dup["status"] == "already_sent"
        assert smtp_instance.send_message.call_count == 1


def test_smtp_temporary_permanent_max_retries_and_secret_redaction(client, db, synthetic_pdf):
    outbox, join_url = _create_outbox(
        client, db, synthetic_pdf, "smtp-err@example.com", "SMTP Err Org"
    )
    provider = SMTPInvitationProvider(
        host="smtp.example.test",
        port=587,
        username="mailer-user",
        password="top-secret-value",
        use_tls=False,
    )
    # Temporary 421 error -> stays queued, secrets & token redacted
    with patch("backend.app.invitations.notifications.smtplib.SMTP") as mock_smtp:
        mock_smtp.return_value.__enter__.return_value.send_message.side_effect = (
            smtplib.SMTPResponseException(
                421, b"Try again top-secret-value " + join_url.encode("utf-8")
            )
        )
        with pytest.raises(NotificationDeliveryError) as exc_info:
            dispatch_outbox_notification(
                db,
                outbox_id=outbox.id,
                organization_id=outbox.organization_id,
                invitation_url=join_url,
                provider=provider,
            )
        assert exc_info.value.permanent is False

    db.refresh(outbox)
    assert outbox.status == NotificationStatus.queued
    assert outbox.attempt_count == 1
    assert "top-secret-value" not in (outbox.last_error or "")
    assert "#token=" not in (outbox.last_error or "") or "[REDACTED]" in (outbox.last_error or "")

    # Permanent 550 error -> immediately marked failed
    with patch("backend.app.invitations.notifications.smtplib.SMTP") as mock_smtp:
        mock_smtp.return_value.__enter__.return_value.send_message.side_effect = (
            smtplib.SMTPResponseException(550, b"Mailbox unavailable")
        )
        with pytest.raises(NotificationDeliveryError) as exc_info:
            dispatch_outbox_notification(
                db,
                outbox_id=outbox.id,
                organization_id=outbox.organization_id,
                invitation_url=join_url,
                provider=provider,
            )
        assert exc_info.value.permanent is True

    db.refresh(outbox)
    assert outbox.status == NotificationStatus.failed
    assert outbox.attempt_count == 2


def test_outbox_skips_revoked_expired_and_cross_tenant(client, db, synthetic_pdf):
    outbox, join_url = _create_outbox(
        client, db, synthetic_pdf, "smtp-skip@example.com", "SMTP Skip Org"
    )

    # Cross-tenant -> not_found
    wrong_org = dispatch_outbox_notification(
        db,
        outbox_id=outbox.id,
        organization_id="00000000-0000-0000-0000-000000000000",
        invitation_url=join_url,
    )
    assert wrong_org["status"] == "not_found"

    # Revoked invitation -> skipped_inactive & failed
    outbox.invitation.status = InvitationStatus.revoked
    db.commit()
    revoked_res = dispatch_outbox_notification(
        db,
        outbox_id=outbox.id,
        organization_id=outbox.organization_id,
        invitation_url=join_url,
    )
    assert revoked_res["status"] == "skipped_inactive"
    db.refresh(outbox)
    assert outbox.status == NotificationStatus.failed

    # Expired invitation -> skipped_inactive
    outbox2, join_url2 = _create_outbox(
        client, db, synthetic_pdf, "smtp-exp@example.com", "SMTP Exp Org"
    )
    outbox2.invitation.expires_at = datetime.now(UTC) - timedelta(hours=1)
    db.commit()
    exp_res = dispatch_outbox_notification(
        db,
        outbox_id=outbox2.id,
        organization_id=outbox2.organization_id,
        invitation_url=join_url2,
    )
    assert exp_res["status"] == "skipped_inactive"


def test_outbox_active_lease_blocks_concurrent_claim_and_expired_lease_recovers(
    client, db, synthetic_pdf
):
    outbox, join_url = _create_outbox(
        client, db, synthetic_pdf, "smtp-lease@example.com", "SMTP Lease Org"
    )
    # Active lease -> blocked
    outbox.processed_at = datetime.now(UTC) + timedelta(seconds=60)
    db.commit()
    blocked = dispatch_outbox_notification(
        db,
        outbox_id=outbox.id,
        organization_id=outbox.organization_id,
        invitation_url=join_url,
    )
    assert blocked["status"] == "already_claimed"

    # Expired lease (simulating crashed worker) -> recovered and sent
    outbox.processed_at = datetime.now(UTC) - timedelta(seconds=10)
    db.commit()
    provider = SMTPInvitationProvider(host="smtp.example.test", port=587, use_tls=False)
    with patch("backend.app.invitations.notifications.smtplib.SMTP"):
        recovered = dispatch_outbox_notification(
            db,
            outbox_id=outbox.id,
            organization_id=outbox.organization_id,
            invitation_url=join_url,
            provider=provider,
        )
        assert recovered["status"] == "sent"
