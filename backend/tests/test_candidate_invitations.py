import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from backend.app.core.config import get_settings
from backend.app.db.models import (
    CandidateAccessSession,
    ConsentDecision,
    ConsentNotice,
    ConsentSource,
    InterviewConsent,
    InterviewInvitation,
    InvitationAuditEvent,
    Membership,
    NotificationOutbox,
    Role,
)
from backend.app.invitations.service import redeem_invitation, token_digest
from backend.tests.test_interviews import _create_session, _foundation, _register

NOTICE_BODY = (
    "Recording, transcription, AI-assisted evidence analysis and summaries require consent."
)


def _notice(db):
    existing = db.scalar(
        select(ConsentNotice).where(ConsentNotice.version == "interview-processing-v1")
    )
    if existing is not None:
        return
    notice = ConsentNotice(
        version="interview-processing-v1",
        title="Interview processing consent",
        body=NOTICE_BODY,
        purposes=["Audio recording", "Transcription", "AI-assisted evidence analysis"],
        content_checksum=hashlib.sha256(NOTICE_BODY.encode()).hexdigest(),
        effective_at=datetime.now(UTC),
    )
    db.add(notice)
    db.commit()


def _session(client, db, synthetic_pdf, email="invite-owner@example.com"):
    headers, profile = _register(client, email, f"Invite {email}")
    job_id, candidate_id = _foundation(client, headers, synthetic_pdf)
    created = _create_session(client, headers, job_id, candidate_id)
    assert created.status_code == 201
    _notice(db)
    return headers, profile, created.json()["id"]


def _create_invitation(client, headers, session_id):
    response = client.post(
        f"/api/v1/interviews/{session_id}/invitations",
        headers=headers,
        json={"delivery_email": "synthetic.candidate@example.com", "expires_in_hours": 24},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _exchange(client, invitation_url):
    token = invitation_url.split("#token=", 1)[1]
    response = client.post("/api/v1/candidate-access/exchange", json={"token": token})
    assert response.status_code == 200, response.text
    return token, response.json()["csrf_token"]


def test_digest_only_one_time_redemption_and_safe_outbox(client, db, synthetic_pdf):
    headers, _, session_id = _session(client, db, synthetic_pdf)
    created = _create_invitation(client, headers, session_id)
    token = created["invitation_url"].split("#token=", 1)[1]

    invitation = db.scalar(select(InterviewInvitation))
    outbox = db.scalar(select(NotificationOutbox))
    assert invitation.token_digest == token_digest(token)
    assert token not in invitation.token_digest
    assert token not in str(outbox.safe_payload)
    assert created["notification_status"] == "queued"
    created_event = db.scalar(select(InvitationAuditEvent))
    assert created_event.event_type == "invitation_created"
    assert created_event.request_id
    assert created_event.notice_version == "interview-processing-v1"

    first = client.post("/api/v1/candidate-access/exchange", json={"token": token})
    assert first.status_code == 200
    cookie = first.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie
    assert "Path=/api/v1/candidate-access" in cookie
    replay = client.post("/api/v1/candidate-access/exchange", json={"token": token})
    assert replay.status_code == 410
    assert replay.json()["detail"] == "Invitation is unavailable"


def test_invitation_and_consent_are_separate_and_revocable(client, db, synthetic_pdf):
    headers, _, session_id = _session(client, db, synthetic_pdf, "decision-owner@example.com")
    created = _create_invitation(client, headers, session_id)
    _, csrf = _exchange(client, created["invitation_url"])
    candidate_headers = {"X-CSRF-Token": csrf}

    accepted = client.post(
        "/api/v1/candidate-access/invitation-decision",
        headers=candidate_headers,
        json={"decision": "accepted"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["consent_status"] == "not_recorded"
    assert db.scalar(select(InterviewConsent)) is None

    consent = client.post(
        "/api/v1/candidate-access/consent-decision",
        headers=candidate_headers,
        json={"decision": "accepted"},
    )
    assert consent.status_code == 200
    row = db.scalar(select(InterviewConsent))
    assert row.decision == ConsentDecision.accepted
    assert row.source == ConsentSource.candidate_self_service
    assert row.recorded_by is None
    assert row.notice_id is not None

    revoked = client.post(
        "/api/v1/candidate-access/consent-revocation",
        headers=candidate_headers,
        json={"reason": "Candidate changed their decision"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["decision"] == "revoked"
    assert (
        client.post(
            "/api/v1/candidate-access/consent-revocation",
            headers=candidate_headers,
            json={"reason": "Repeated request"},
        ).status_code
        == 409
    )
    blocked_audio = client.post(
        f"/api/v1/interviews/{session_id}/audio",
        headers=headers,
        files={"file": ("synthetic.wav", b"not-used-without-consent", "audio/wav")},
    )
    assert blocked_audio.status_code == 409
    assert "Active interview consent" in blocked_audio.json()["detail"]


def test_declined_consent_does_not_decline_interview_or_enable_processing(
    client, db, synthetic_pdf
):
    headers, _, session_id = _session(client, db, synthetic_pdf, "decline-owner@example.com")
    created = _create_invitation(client, headers, session_id)
    _, csrf = _exchange(client, created["invitation_url"])
    candidate_headers = {"X-CSRF-Token": csrf}
    client.post(
        "/api/v1/candidate-access/invitation-decision",
        headers=candidate_headers,
        json={"decision": "accepted"},
    )
    declined = client.post(
        "/api/v1/candidate-access/consent-decision",
        headers=candidate_headers,
        json={"decision": "declined"},
    )
    assert declined.status_code == 200
    details = client.get("/api/v1/candidate-access/interview").json()
    assert details["invitation_status"] == "accepted"
    assert details["consent_status"] == "declined"
    blocked = client.post(
        f"/api/v1/interviews/{session_id}/audio",
        headers=headers,
        files={"file": ("synthetic.wav", b"not-used", "audio/wav")},
    )
    assert blocked.status_code == 409


def test_rbac_tenant_reissue_expiry_and_session_logout(client, db, synthetic_pdf):
    headers, profile, session_id = _session(client, db, synthetic_pdf, "rbac-owner@example.com")
    other_headers, _, other_session = _session(client, db, synthetic_pdf, "other-owner@example.com")
    created = _create_invitation(client, headers, session_id)
    invitation_id = created["id"]

    membership = db.query(Membership).filter_by(user_id=profile["id"]).one()
    membership.role = Role.reviewer
    db.commit()
    assert (
        client.get(f"/api/v1/interviews/{session_id}/invitations", headers=headers).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/interviews/{session_id}/invitations",
            headers=headers,
            json={"delivery_email": "blocked@example.com"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/interviews/{other_session}/invitations/{invitation_id}/revoke",
            headers={**other_headers, "X-Request-ID": invitation_id},
            json={"reason": "Cross tenant attempt"},
        ).status_code
        == 404
    )

    membership.role = Role.owner
    db.commit()
    replacement = client.post(
        f"/api/v1/interviews/{session_id}/invitations/{invitation_id}/reissue",
        headers=headers,
    )
    assert replacement.status_code == 201
    old_token = created["invitation_url"].split("#token=", 1)[1]
    assert (
        client.post("/api/v1/candidate-access/exchange", json={"token": old_token}).status_code
        == 410
    )

    _, csrf = _exchange(client, replacement.json()["invitation_url"])
    assert client.get("/api/v1/candidate-access/interview").status_code == 200
    assert client.get(f"/api/v1/interviews/{session_id}").status_code == 401
    assert (
        client.post("/api/v1/candidate-access/logout", headers={"X-CSRF-Token": csrf}).status_code
        == 204
    )
    assert client.get("/api/v1/candidate-access/interview").status_code == 401
    assert (
        client.post(
            "/api/v1/candidate-access/consent-decision",
            headers=headers,
            json={"decision": "accepted"},
        ).status_code
        == 401
    )

    expired = db.scalar(
        select(InterviewInvitation).where(InterviewInvitation.id == replacement.json()["id"])
    )
    expired.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    assert db.scalar(select(CandidateAccessSession)).revoked_at is not None


def test_origin_csrf_session_expiry_and_production_cookie(
    client, db, synthetic_pdf, monkeypatch
):
    headers, _, session_id = _session(
        client, db, synthetic_pdf, "security-owner@example.com"
    )
    created = _create_invitation(client, headers, session_id)
    token = created["invitation_url"].split("#token=", 1)[1]
    rejected = client.post(
        "/api/v1/candidate-access/exchange",
        headers={"Origin": "https://attacker.example"},
        json={"token": token},
    )
    assert rejected.status_code == 403

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "synthetic-production-secret-key-for-tests")
    get_settings.cache_clear()
    try:
        exchanged = client.post(
            "/api/v1/candidate-access/exchange",
            headers={"Origin": "http://localhost:5173"},
            json={"token": token},
        )
        assert exchanged.status_code == 200
        assert "Secure" in exchanged.headers["set-cookie"]
        csrf = exchanged.json()["csrf_token"]
        assert client.post(
            "/api/v1/candidate-access/invitation-decision",
            headers={
                "Origin": "http://localhost:5173",
                "X-CSRF-Token": "incorrect-token",
            },
            json={"decision": "accepted"},
        ).status_code == 403

        access = db.scalar(select(CandidateAccessSession))
        access.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
        assert client.get("/api/v1/candidate-access/interview").status_code == 401
        assert csrf
    finally:
        get_settings.cache_clear()


def test_failed_candidate_session_commit_rolls_back_redemption(
    client, db, synthetic_pdf, monkeypatch
):
    headers, _, session_id = _session(
        client, db, synthetic_pdf, "rollback-owner@example.com"
    )
    created = _create_invitation(client, headers, session_id)
    token = created["invitation_url"].split("#token=", 1)[1]
    original_commit = db.commit

    def fail_commit() -> None:
        raise OperationalError("synthetic commit failure", {}, RuntimeError("failure"))

    monkeypatch.setattr(db, "commit", fail_commit)
    with pytest.raises(OperationalError):
        redeem_invitation(db, token)
    db.rollback()
    monkeypatch.setattr(db, "commit", original_commit)
    db.expire_all()

    invitation = db.scalar(
        select(InterviewInvitation).where(InterviewInvitation.id == created["id"])
    )
    assert invitation.status.value == "pending"
    assert db.scalars(select(CandidateAccessSession)).all() == []
