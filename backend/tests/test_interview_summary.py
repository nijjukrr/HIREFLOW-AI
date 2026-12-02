from backend.app.core.security import hash_password
from backend.app.db.models import (
    InterviewAudioAsset,
    InterviewAudioStatus,
    InterviewSummary,
    InterviewSummaryRevision,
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
            "full_name": "Summary Tester",
            "organization_name": org,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).json()
    return token, me["id"]


def _setup_session_with_transcript(
    client, db, token: str, user_id: str, synthetic_pdf: bytes
):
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

    org = db.query(Organization).order_by(Organization.created_at.desc()).first()
    asset = InterviewAudioAsset(
        organization_id=org.id,
        session_id=sess_id,
        consent_id=consent["id"],
        original_filename="test.wav",
        media_type="audio/wav",
        size_bytes=128,
        content_hash=f"hash-{sess_id}",
        status=InterviewAudioStatus.completed,
        uploaded_by=user_id,
    )
    db.add(asset)
    db.flush()

    seg1 = InterviewTranscriptSegment(
        organization_id=org.id,
        session_id=sess_id,
        audio_asset_id=asset.id,
        segment_index=0,
        start_seconds=1.0,
        end_seconds=4.5,
        original_text="I built production APIs with Python and FastAPI.",
        current_revision_number=1,
    )
    seg2 = InterviewTranscriptSegment(
        organization_id=org.id,
        session_id=sess_id,
        audio_asset_id=asset.id,
        segment_index=1,
        start_seconds=5.0,
        end_seconds=9.0,
        original_text="I have used Docker containers locally.",
        current_revision_number=1,
    )
    db.add_all([seg1, seg2])
    db.flush()
    for seg, text in (
        (seg1, "I built production APIs with Python and FastAPI."),
        (seg2, "I have used Docker containers locally."),
    ):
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
            segment_id=seg1.id,
            question_id=questions[0]["id"],
            criterion_id=questions[0]["criterion_id"],
            linked_by=user_id,
        )
    )
    db.add(
        InterviewTranscriptLink(
            organization_id=org.id,
            session_id=sess_id,
            segment_id=seg2.id,
            question_id=questions[1]["id"],
            criterion_id=questions[1]["criterion_id"],
            linked_by=user_id,
        )
    )
    db.commit()
    return sess_id, consent["id"], questions


def test_summary_requires_active_consent_and_m5d_run(client, db, synthetic_pdf):
    token, uid = _register(client, "sum-prereq@example.com", "Sum Prereq Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, consent_id, _ = _setup_session_with_transcript(
        client, db, token, uid, synthetic_pdf
    )

    # Without M5D run -> 409
    res = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    assert res.status_code == 409

    # Run M5D, then revoke consent -> 409
    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
            headers=hdr,
            json={"provider": "deterministic"},
        ).status_code
        == 201
    )
    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/consents/{consent_id}/revoke",
            headers=hdr,
            json={"reason": "Withdrawn"},
        ).status_code
        == 200
    )
    res_revoked = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    assert res_revoked.status_code == 409


def test_summary_uses_effective_reviewed_states_and_exact_evidence(
    client, db, synthetic_pdf
):
    token, uid = _register(client, "sum-effective@example.com", "Sum Effective Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, _, _ = _setup_session_with_transcript(
        client, db, token, uid, synthetic_pdf
    )

    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
            headers=hdr,
            json={"provider": "deterministic"},
        ).status_code
        == 201
    )
    m5d = client.get(f"/api/v1/interviews/{sess_id}/answer-evidence", headers=hdr).json()
    not_evidenced_finding = next(
        f for f in m5d["findings"] if f["effective_state"] == "not_evidenced"
    )

    # Reviewer overrides not_evidenced -> related_evidence
    rev = client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/findings/{not_evidenced_finding['id']}/reviews",
        headers=hdr,
        json={
            "decision": "corrected",
            "corrected_state": "related_evidence",
            "corrected_summary": "Clarified verbally in follow-up.",
            "comment": "Reviewed follow-up notes.",
        },
    )
    assert rev.status_code == 201

    gen = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    assert gen.status_code == 201
    body = gen.json()
    summary = body["summary"]
    assert summary is not None
    assert summary["is_stale"] is False
    assert summary["current_revision"]["status"] == "proposed"
    payload = summary["current_revision"]["structured_payload"]

    # Effective state reflected in overview & question_summaries
    q_map = {q["finding_id"]: q for q in payload["question_summaries"]}
    assert q_map[not_evidenced_finding["id"]]["effective_state"] == "related_evidence"
    assert q_map[not_evidenced_finding["id"]]["segments"] == []  # no invented evidence

    # Exact quote and timestamps preserved for direct_evidence finding
    direct_q = next(
        q for q in payload["question_summaries"] if q["effective_state"] == "direct_evidence"
    )
    assert direct_q["segments"][0]["start_seconds"] == 1.0
    assert direct_q["segments"][0]["end_seconds"] == 4.5
    assert "Python and FastAPI" in direct_q["segments"][0]["text"]


def test_rejected_finding_requires_human_verification_in_summary(client, db, synthetic_pdf):
    token, uid = _register(client, "sum-rejected@example.com", "Sum Rejected Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, _, _ = _setup_session_with_transcript(client, db, token, uid, synthetic_pdf)
    assert client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr,
        json={"provider": "deterministic"},
    ).status_code == 201
    finding = client.get(
        f"/api/v1/interviews/{sess_id}/answer-evidence", headers=hdr
    ).json()["findings"][0]
    assert client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/findings/{finding['id']}/reviews",
        headers=hdr,
        json={"decision": "rejected", "comment": "Automated classification is unsupported"},
    ).status_code == 201

    generated = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    assert generated.status_code == 201
    payload = generated.json()["summary"]["current_revision"]["structured_payload"]
    item = next(row for row in payload["question_summaries"] if row["finding_id"] == finding["id"])
    assert item["effective_state"] == "requires_human_verification"
    assert "reviewer rejected" in item["summary"].lower()


def test_summary_edit_approve_stale_and_preserve_approved_revision(
    client, db, synthetic_pdf
):
    token, uid = _register(client, "sum-stale@example.com", "Sum Stale Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, _, _ = _setup_session_with_transcript(
        client, db, token, uid, synthetic_pdf
    )
    client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    m5d = client.get(f"/api/v1/interviews/{sess_id}/answer-evidence", headers=hdr).json()

    # Generate + edit + approve
    gen = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    assert gen.status_code == 201
    edited = client.patch(
        f"/api/v1/interviews/{sess_id}/summary",
        headers=hdr,
        json={
            "summary_text": "Recruiter-edited summary noting Python evidence and gaps.",
            "change_note": "Clarified phrasing",
        },
    )
    assert edited.status_code == 200
    assert edited.json()["summary"]["current_revision_number"] == 2
    assert len(edited.json()["summary"]["revisions"]) == 2

    approved = client.patch(
        f"/api/v1/interviews/{sess_id}/summary",
        headers=hdr,
        json={"status": "approved", "change_note": "Approved for hiring panel"},
    )
    assert approved.status_code == 200
    assert approved.json()["summary"]["current_revision"]["status"] == "approved"
    assert approved.json()["summary"]["current_revision_number"] == 3
    assert approved.json()["summary"]["is_stale"] is False

    duplicate_approval = client.patch(
        f"/api/v1/interviews/{sess_id}/summary",
        headers=hdr,
        json={"status": "approved"},
    )
    assert duplicate_approval.status_code == 409

    combined_edit_approval = client.patch(
        f"/api/v1/interviews/{sess_id}/summary",
        headers=hdr,
        json={"summary_text": "This edit must receive a separate approval.", "status": "approved"},
    )
    assert combined_edit_approval.status_code == 422

    # Mutate M5D via a new review decision -> summary becomes stale, approved revision preserved
    target_finding = m5d["findings"][0]
    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/answer-evidence/findings/{target_finding['id']}/reviews",
            headers=hdr,
            json={"decision": "accepted", "comment": "Verified transcript quote"},
        ).status_code
        == 201
    )

    fetched = client.get(f"/api/v1/interviews/{sess_id}/summary", headers=hdr)
    assert fetched.status_code == 200
    assert fetched.json()["summary"]["is_stale"] is True
    assert fetched.json()["summary"]["current_revision"]["status"] == "approved"
    assert len(fetched.json()["summary"]["revisions"]) == 3

    # Explicit regeneration creates a new proposed summary
    regen = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    assert regen.status_code == 201
    assert regen.json()["summary"]["is_stale"] is False
    assert regen.json()["summary"]["current_revision"]["status"] == "proposed"


def test_summary_gemini_disabled_and_fallback(client, db, synthetic_pdf):
    token, uid = _register(client, "sum-gemini@example.com", "Sum Gemini Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, _, _ = _setup_session_with_transcript(
        client, db, token, uid, synthetic_pdf
    )
    client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr,
        json={"provider": "deterministic"},
    )

    no_fb = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "gemini", "fallback_to_deterministic": False},
    )
    assert no_fb.status_code == 409

    with_fb = client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "gemini", "fallback_to_deterministic": True},
    )
    assert with_fb.status_code == 201
    assert with_fb.json()["summary"]["fallback_reason"] is not None


def test_summary_permissions_and_cross_tenant_isolation(client, db, synthetic_pdf):
    token_a, uid_a = _register(client, "sum-owner@example.com", "Sum Org A")
    token_b, _ = _register(client, "sum-other@example.com", "Sum Org B")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    sess_id, _, _ = _setup_session_with_transcript(
        client, db, token_a, uid_a, synthetic_pdf
    )
    client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr_a,
        json={"provider": "deterministic"},
    )
    client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr_a,
        json={"provider": "deterministic"},
    )

    # Create a reviewer in Org A
    org_a = db.query(Organization).filter_by(name="Sum Org A").one()
    reviewer = User(
        email="sum-reviewer@example.com",
        password_hash=hash_password("StrongPassword123!"),
        full_name="Reviewer",
    )
    db.add(reviewer)
    db.flush()
    db.add(Membership(user_id=reviewer.id, organization_id=org_a.id, role=Role.reviewer))
    db.commit()

    rev_token = client.post(
        "/api/v1/auth/login",
        json={"email": "sum-reviewer@example.com", "password": "StrongPassword123!"},
    ).json()["access_token"]
    hdr_rev = {"Authorization": f"Bearer {rev_token}"}

    # Reviewer can read, cannot generate or edit
    assert client.get(f"/api/v1/interviews/{sess_id}/summary", headers=hdr_rev).status_code == 200
    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/summary/generate",
            headers=hdr_rev,
            json={"provider": "deterministic"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/interviews/{sess_id}/summary",
            headers=hdr_rev,
            json={"status": "approved"},
        ).status_code
        == 403
    )

    # Cross-tenant Org B gets 404
    assert client.get(f"/api/v1/interviews/{sess_id}/summary", headers=hdr_b).status_code == 404
    assert (
        client.post(
            f"/api/v1/interviews/{sess_id}/summary/generate",
            headers=hdr_b,
            json={"provider": "deterministic"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/interviews/{sess_id}/summary",
            headers=hdr_b,
            json={"status": "approved"},
        ).status_code
        == 404
    )


def test_summary_redacted_on_consent_revocation_and_completion_independent(
    client, db, synthetic_pdf
):
    token, uid = _register(client, "sum-redact@example.com", "Sum Redact Org")
    hdr = {"Authorization": f"Bearer {token}"}
    sess_id, consent_id, _ = _setup_session_with_transcript(
        client, db, token, uid, synthetic_pdf
    )
    client.post(
        f"/api/v1/interviews/{sess_id}/answer-evidence/analyze",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    client.post(
        f"/api/v1/interviews/{sess_id}/summary/generate",
        headers=hdr,
        json={"provider": "deterministic"},
    )
    client.patch(
        f"/api/v1/interviews/{sess_id}/summary",
        headers=hdr,
        json={"summary_text": "Sensitive candidate quote note", "change_note": "edit"},
    )

    # Session completion works independently without summary approval
    comp = client.patch(
        f"/api/v1/interviews/{sess_id}",
        headers=hdr,
        json={"status": "completed"},
    )
    assert comp.status_code == 200
    assert comp.json()["status"] == "completed"

    # Consent revocation redacts summary and every historical revision
    rev = client.post(
        f"/api/v1/interviews/{sess_id}/consents/{consent_id}/revoke",
        headers=hdr,
        json={"reason": "Candidate requested erasure"},
    )
    assert rev.status_code == 200

    fetched = client.get(f"/api/v1/interviews/{sess_id}/summary", headers=hdr)
    assert fetched.status_code == 200
    assert fetched.json()["summary"]["current_revision"]["status"] == "redacted"
    assert fetched.json()["summary"]["current_revision"]["summary_text"] == "[REDACTED]"
    assert fetched.json()["summary"]["current_revision"]["structured_payload"] == {}
    for revision in fetched.json()["summary"]["revisions"]:
        assert revision["status"] == "redacted"
        assert revision["summary_text"] == "[REDACTED]"
        assert revision["structured_payload"] == {}

    db_revs = (
        db.query(InterviewSummaryRevision)
        .join(InterviewSummary)
        .filter(InterviewSummary.session_id == sess_id)
        .all()
    )
    assert len(db_revs) == 3
    assert all(r.summary_text == "[REDACTED]" and r.structured_payload == {} for r in db_revs)
