import io
import wave
from pathlib import Path

from backend.app.core.config import get_settings
from backend.app.interviews import transcription as tx_mod
from backend.app.interviews.transcription import (
    REDACTED_PLACEHOLDER,
    TranscriptChunk,
    TranscriptionOutput,
)


def _make_wav(duration_seconds: float = 0.25, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    nframes = int(duration_seconds * sample_rate)
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * nframes)
    return buf.getvalue()


def _register(client, email: str, org: str) -> tuple[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Audio Tester",
            "organization_name": org,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    return token, me["id"]


def _setup_session(client, token: str, user_id: str, synthetic_pdf: bytes):
    hdr = {"Authorization": f"Bearer {token}"}
    job_id = client.post(
        "/api/v1/jobs",
        headers=hdr,
        json={"title": "Backend Eng", "description": "Python FastAPI and PostgreSQL backend."},
    ).json()["id"]
    client.post(
        f"/api/v1/jobs/{job_id}/criteria",
        headers=hdr,
        json={
            "name": "Python",
            "description": "Production Python experience",
            "category": "skill",
            "weight": 100,
            "is_required": True,
            "terms": ["Python"],
            "related_terms": [],
        },
    )
    cand_id = client.post(
        "/api/v1/candidates/resumes",
        headers=hdr,
        files={"file": ("cand.pdf", synthetic_pdf, "application/pdf")},
    ).json()["candidate_id"]
    client.post(
        "/api/v1/evaluations", headers=hdr, json={"job_id": job_id, "candidate_id": cand_id}
    )
    sess_id = client.post(
        "/api/v1/interviews",
        headers=hdr,
        json={
            "job_id": job_id,
            "candidate_id": cand_id,
            "stage": "Technical Screen",
            "interviewer_ids": [user_id],
        },
    ).json()["id"]
    client.post(
        f"/api/v1/interviews/{sess_id}/questions/generate",
        headers=hdr,
        json={"provider": "deterministic", "question_count": 1},
    )
    q = client.get(f"/api/v1/interviews/{sess_id}/questions", headers=hdr).json()[0]
    return sess_id, q["criterion_id"], q["id"]


def test_audio_upload_consent_gate_validation_review_link_and_revocation(
    client, synthetic_pdf, monkeypatch
):
    token, user_id = _register(client, "aud1@example.com", "Audio Org 1")
    other_token, _ = _register(client, "aud2@example.com", "Audio Org 2")
    hdr = {"Authorization": f"Bearer {token}"}
    other_hdr = {"Authorization": f"Bearer {other_token}"}

    sess_id, criterion_id, q_id = _setup_session(client, token, user_id, synthetic_pdf)
    wav_bytes = _make_wav()

    # 1. Consent gate: upload without consent -> 409
    no_consent = client.post(
        f"/api/v1/interviews/{sess_id}/audio",
        headers=hdr,
        files={"file": ("interview.wav", wav_bytes, "audio/wav")},
    )
    assert no_consent.status_code == 409

    # Record active consent
    consent = client.post(
        f"/api/v1/interviews/{sess_id}/consents",
        headers=hdr,
        json={
            "consent_type": "interview_processing",
            "notice_version": "v1",
            "confirmation_method": "verbal",
        },
    ).json()

    # 2. Validation: non-WAV / bad header rejected
    bad_ext = client.post(
        f"/api/v1/interviews/{sess_id}/audio",
        headers=hdr,
        files={"file": ("interview.mp3", wav_bytes, "audio/mpeg")},
    )
    assert bad_ext.status_code == 400
    bad_magic = client.post(
        f"/api/v1/interviews/{sess_id}/audio",
        headers=hdr,
        files={"file": ("fake.wav", b"NOT_A_WAV_FILE", "audio/wav")},
    )
    assert bad_magic.status_code == 400

    # 3. Mock Whisper Tiny transcriber and upload valid WAV
    class FakeTranscriber:
        def transcribe_wav(self, _wav_bytes: bytes) -> TranscriptionOutput:
            return TranscriptionOutput(
                language="en",
                segments=[
                    TranscriptChunk(
                        start_seconds=0.0,
                        end_seconds=0.25,
                        text="I built FastAPI services in Python.",
                        uncertainty=0.12,
                    )
                ],
                latency_ms=15,
                model_name="openai/whisper-tiny",
            )

    monkeypatch.setattr(tx_mod, "default_transcriber", lambda: FakeTranscriber())

    up = client.post(
        f"/api/v1/interviews/{sess_id}/audio",
        headers=hdr,
        files={"file": ("interview.wav", wav_bytes, "audio/wav")},
    )
    assert up.status_code == 202
    asset = up.json()
    assert asset["status"] == "completed"
    assert asset["model_name"] == "openai/whisper-tiny"

    # Cross-tenant isolation -> 404
    cross = client.get(f"/api/v1/interviews/{sess_id}/transcript", headers=other_hdr)
    assert cross.status_code == 404

    # 4. Transcript review, approval, and linking
    tx = client.get(f"/api/v1/interviews/{sess_id}/transcript", headers=hdr).json()
    assert tx["has_active_consent"] is True
    assert len(tx["segments"]) == 1
    seg_id = tx["segments"][0]["id"]
    assert tx["segments"][0]["current_revision"]["status"] == "proposed"

    # Cannot link before approval
    unapproved_link = client.post(
        f"/api/v1/interviews/{sess_id}/transcript/links",
        headers=hdr,
        json={"segment_id": seg_id, "question_id": q_id, "criterion_id": criterion_id},
    )
    assert unapproved_link.status_code == 409

    # Edit + approve
    edited = client.patch(
        f"/api/v1/interviews/{sess_id}/transcript/segments/{seg_id}",
        headers=hdr,
        json={"text": "I built FastAPI and PostgreSQL services in Python.", "status": "approved"},
    )
    assert edited.status_code == 200
    assert edited.json()["current_revision"]["status"] == "approved"
    assert edited.json()["current_revision_number"] == 2

    linked = client.post(
        f"/api/v1/interviews/{sess_id}/transcript/links",
        headers=hdr,
        json={
            "segment_id": seg_id,
            "question_id": q_id,
            "criterion_id": criterion_id,
            "note": "Strong",
        },
    )
    assert linked.status_code == 201

    # 5. Consent revocation purges raw audio file & redacts transcript text
    rev = client.post(
        f"/api/v1/interviews/{sess_id}/consents/{consent['id']}/revoke",
        headers=hdr,
        json={"reason": "Candidate withdrew consent"},
    )
    assert rev.status_code == 200

    storage_root = Path(get_settings().private_storage_root)
    assert not list(storage_root.rglob("*.wav"))

    tx_after = client.get(f"/api/v1/interviews/{sess_id}/transcript", headers=hdr).json()
    assert tx_after["has_active_consent"] is False
    assert tx_after["audio_assets"][0]["status"] == "purged_on_revocation"
    assert tx_after["segments"][0]["current_revision"]["status"] == "redacted"
    assert tx_after["segments"][0]["current_revision"]["text"] == REDACTED_PLACEHOLDER

    # Redacted segment cannot be edited
    edit_redacted = client.patch(
        f"/api/v1/interviews/{sess_id}/transcript/segments/{seg_id}",
        headers=hdr,
        json={"text": "Attempt restore"},
    )
    assert edit_redacted.status_code == 409


def test_transcription_race_guard_discards_if_consent_revoked_midflight(
    client, db, synthetic_pdf, monkeypatch
):
    token, user_id = _register(client, "race@example.com", "Race Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, _, _ = _setup_session(client, token, user_id, synthetic_pdf)
    consent = client.post(
        f"/api/v1/interviews/{sess_id}/consents",
        headers=hdr,
        json={
            "consent_type": "interview_processing",
            "notice_version": "v1",
            "confirmation_method": "verbal",
        },
    ).json()

    from datetime import UTC, datetime

    from backend.app.db.models import InterviewConsent

    class RevokingDuringInferenceTranscriber:
        def transcribe_wav(self, _wav_bytes: bytes) -> TranscriptionOutput:
            # Simulate concurrent consent revocation while Whisper is running
            row = db.get(InterviewConsent, consent["id"])
            row.revoked_at = datetime.now(UTC)
            row.revoked_by = user_id
            row.revocation_reason = "Mid-flight revocation"
            db.commit()
            return TranscriptionOutput(
                language="en",
                segments=[TranscriptChunk(0.0, 0.25, "Should never be persisted.")],
                latency_ms=5,
                model_name="openai/whisper-tiny",
            )

    monkeypatch.setattr(tx_mod, "default_transcriber", lambda: RevokingDuringInferenceTranscriber())

    up = client.post(
        f"/api/v1/interviews/{sess_id}/audio",
        headers=hdr,
        files={"file": ("race.wav", _make_wav(), "audio/wav")},
    )
    assert up.status_code == 202
    assert up.json()["status"] == "purged_on_revocation"

    tx = client.get(f"/api/v1/interviews/{sess_id}/transcript", headers=hdr).json()
    assert tx["segments"] == []
    storage_root = Path(get_settings().private_storage_root)
    assert not list(storage_root.rglob("*.wav"))
