from backend.app.core.security import hash_password
from backend.app.db.models import (
    InterviewTranscriptLink,
    InterviewTranscriptRevision,
    InterviewTranscriptSegment,
    InterviewTranscriptStatus,
    Membership,
    Organization,
    Role,
    User,
)


def _register(client, email: str, org: str) -> tuple[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Answer Evidence Tester",
            "organization_name": org,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    return token, me["id"]


def _setup_approved_questions(client, token: str, user_id: str, synthetic_pdf: bytes):
    hdr = {"Authorization": f"Bearer {token}"}
    job_id = client.post(
        "/api/v1/jobs",
        headers=hdr,
        json={"title": "Backend Eng", "description": "Python FastAPI and Kubernetes services."},
    ).json()["id"]
    for name, terms, related in [
        ("Python", ["Python"], ["Django"]),
        ("Kubernetes", ["Kubernetes"], ["Docker"]),
        ("PostgreSQL", ["PostgreSQL"], ["SQL"]),
    ]:
        client.post(
            f"/api/v1/jobs/{job_id}/criteria",
            headers=hdr,
            json={
                "name": name,
                "description": f"Experience with {name}",
                "category": "skill",
                "weight": 30,
                "is_required": True,
                "terms": terms,
                "related_terms": related,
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
            "stage": "Screen",
            "interviewer_ids": [user_id],
        },
    ).json()["id"]
    consent = client.post(
        f"/api/v1/interviews/{sess_id}/consents",
        headers=hdr,
        json={
            "consent_type": "interview_processing",
            "notice_version": "v1",
            "confirmation_method": "verbal",
        },
    ).json()
    client.post(
        f"/api/v1/interviews/{sess_id}/questions/generate",
        headers=hdr,
        json={"provider": "deterministic", "question_count": 3},
    )
    questions = client.get(f"/api/v1/interviews/{sess_id}/questions", headers=hdr).json()
    for q in questions:
        client.patch(
            f"/api/v1/interviews/{sess_id}/questions/{q['id']}",
            headers=hdr,
            json={"status": "approved"},
        )
    return sess_id, consent["id"], questions


def test_answer_evidence_matching_negation_reviewer_rbac_and_revocation(
    client, db, synthetic_pdf
):
    token, user_id = _register(client, "ae1@example.com", "AE Org 1")
    other_token, _ = _register(client, "ae2@example.com", "AE Org 2")
    hdr = {"Authorization": f"Bearer {token}"}
    other_hdr = {"Authorization": f"Bearer {other_token}"}

    sess_id, consent_id, questions = _setup_approved_questions(
        client, token, user_id, synthetic_pdf
    )
    q_by_crit = {q["criterion_name"]: q for q in questions}

    # Create a separate audio asset row + approved transcript segments directly
    from backend.app.db.models import InterviewAudioAsset, InterviewAudioStatus

    org = db.query(Organization).filter_by(name="AE Org 1").one()
    asset = InterviewAudioAsset(
        organization_id=org.id,
        session_id=sess_id,
        consent_id=consent_id,
        original_filename="test.wav",
        media_type="audio/wav",
        size_bytes=128,
        content_hash="hash-ae-1",
        status=InterviewAudioStatus.completed,
        uploaded_by=user_id,
    )
    db.add(asset)
    db.flush()

    def add_seg(idx: int, text: str, q_id: str | None, crit_id: str):
        seg = InterviewTranscriptSegment(
            organization_id=org.id,
            session_id=sess_id,
            audio_asset_id=asset.id,
            segment_index=idx,
            start_seconds=float(idx * 5),
            end_seconds=float(idx * 5 + 4),
            original_text=text,
            current_revision_number=1,
        )
        db.add(seg)
        db.flush()
        db.add(
            InterviewTranscriptRevision(
                organization_id=org.id,
                segment_id=seg.id,
                revision_number=1,
                text=text,
                status=InterviewTranscriptStatus.approved,
                edited_by=user_id,
            )
        )
        db.add(
            InterviewTranscriptLink(
                organization_id=org.id,
                session_id=sess_id,
                segment_id=seg.id,
                question_id=q_id,
                criterion_id=crit_id,
                linked_by=user_id,
            )
        )

    # Q1 (Python): direct match
    add_seg(
        0,
        "I built backend APIs in Python and FastAPI.",
        q_by_crit["Python"]["id"],
        q_by_crit["Python"]["criterion_id"],
    )
    # Q2 (Kubernetes): negated wording -> must flag requires_human_verification
    add_seg(
        1,
        "I have never used Kubernetes in production, only local tests.",
        q_by_crit["Kubernetes"]["id"],
        q_by_crit["Kubernetes"]["criterion_id"],
    )
    # Q3 (PostgreSQL): criterion-only link (question_id=None) -> must NOT be attributed to Q3!
    add_seg(
        2,
        "I tuned PostgreSQL indexes.",
        None,
        q_by_crit["PostgreSQL"]["criterion_id"],
    )
    db.commit()

    # Gemini disabled without fallback -> 409
    gem_err = client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr,
        json={"provider": "gemini", "fallback_to_deterministic": False},
    )
    assert gem_err.status_code == 409

    # Gemini with fallback -> 201 deterministic fallback recorded
    run_res = client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr,
        json={"provider": "gemini", "fallback_to_deterministic": True},
    )
    assert run_res.status_code == 201
    assert run_res.json()["provider_name"] == "deterministic"
    assert "fallback" in run_res.json()["fallback_reason"].lower()

    ev_res = client.get(f"/api/v1/interviews/{sess_id}/answer-evidence", headers=hdr)
    assert ev_res.status_code == 200
    findings = {f["criterion_name"]: f for f in ev_res.json()["findings"]}
    assert findings["Python"]["effective_state"] == "direct_evidence"
    assert findings["Kubernetes"]["effective_state"] == "requires_human_verification"
    assert findings["PostgreSQL"]["effective_state"] == "not_evidenced"
    assert findings["PostgreSQL"]["segments"] == []

    # Reviewer RBAC: reviewer can review finding, but cannot run analysis
    rev_user = User(
        email="reviewer@example.com",
        full_name="Panel Reviewer",
        password_hash=hash_password("StrongPassword123!"),
        is_active=True,
    )
    db.add(rev_user)
    db.flush()
    db.add(Membership(user_id=rev_user.id, organization_id=org.id, role=Role.reviewer))
    db.commit()
    rev_token = client.post(
        "/api/v1/auth/login",
        json={"email": "reviewer@example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    rev_hdr = {"Authorization": f"Bearer {rev_token}"}

    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
            headers=rev_hdr,
            json={"provider": "deterministic"},
        ).status_code
        == 403
    )

    k8s_finding_id = findings["Kubernetes"]["id"]
    rev_post = client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/findings/{k8s_finding_id}/reviews",
        headers=rev_hdr,
        json={
            "decision": "corrected",
            "corrected_state": "not_evidenced",
            "comment": "Candidate explicitly stated no production Kubernetes experience.",
        },
    )
    assert rev_post.status_code == 201

    updated = client.get(f"/api/v1/interviews/{sess_id}/answer-evidence", headers=hdr).json()
    updated_k8s = {f["criterion_name"]: f for f in updated["findings"]}["Kubernetes"]
    assert updated_k8s["original_state"] == "requires_human_verification"
    assert updated_k8s["effective_state"] == "not_evidenced"

    # Cross-tenant isolation -> 404
    assert (
        client.get(f"/api/v1/interviews/{sess_id}/answer-evidence", headers=other_hdr).status_code
        == 404
    )

    # Consent revocation redacts findings and blocks new analysis
    client.post(
        f"/api/v1/interviews/{sess_id}/consents/{consent_id}/revoke",
        headers=hdr,
        json={"reason": "Withdrawn"},
    )
    after_rev = client.get(f"/api/v1/interviews/{sess_id}/answer-evidence", headers=hdr).json()
    assert after_rev["findings"][0]["summary"] == "[REDACTED]"
    assert after_rev["findings"][0]["segments"] == []
    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
            headers=hdr,
            json={"provider": "deterministic"},
        ).status_code
        == 409
    )
