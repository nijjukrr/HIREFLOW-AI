import pytest
from sqlalchemy import select

from backend.app.db.models import EvidenceState, InterviewSession, Membership, Role
from backend.app.interviews.providers import (
    GeneratedQuestion,
    GeneratedQuestionSet,
    ProviderResult,
    QuestionProviderError,
)
from backend.app.interviews.service import generate_questions


def _register(client, email: str, organization: str) -> tuple[dict[str, str], dict]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": f"{organization} Owner",
            "organization_name": organization,
        },
    )
    assert response.status_code == 201
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    profile = client.get("/api/v1/auth/me", headers=headers).json()
    return headers, profile


def _foundation(client, headers: dict[str, str], synthetic_pdf: bytes) -> tuple[str, str]:
    job = client.post(
        "/api/v1/jobs",
        headers=headers,
        json={
            "title": "Synthetic Interview Engineer",
            "location": "Remote",
            "description": "Build traceable Python services and explain technical decisions.",
        },
    )
    assert job.status_code == 201
    job_id = job.json()["id"]
    for payload in (
        {
            "name": "Python",
            "description": "Production Python engineering",
            "category": "skill",
            "weight": 60,
            "is_required": True,
            "terms": ["Python"],
            "related_terms": [],
        },
        {
            "name": "Kubernetes",
            "description": "Container orchestration",
            "category": "technical",
            "weight": 40,
            "is_required": True,
            "terms": ["Kubernetes"],
            "related_terms": ["Docker"],
        },
    ):
        response = client.post(
            f"/api/v1/jobs/{job_id}/criteria", headers=headers, json=payload
        )
        assert response.status_code == 201
    uploaded = client.post(
        "/api/v1/candidates/resumes",
        headers=headers,
        files={"file": ("synthetic.pdf", synthetic_pdf, "application/pdf")},
    )
    assert uploaded.status_code == 202
    return job_id, uploaded.json()["candidate_id"]


def _create_session(client, headers, job_id, candidate_id, interviewer_ids=None):
    return client.post(
        "/api/v1/interviews",
        headers=headers,
        json={
            "job_id": job_id,
            "candidate_id": candidate_id,
            "stage": "Technical screen",
            "timezone": "Asia/Kolkata",
            "duration_minutes": 45,
            "notes": "Synthetic Phase A session",
            "interviewer_ids": interviewer_ids or [],
        },
    )


def test_session_crud_tenant_isolation_and_rbac(client, db, synthetic_pdf):
    owner, owner_profile = _register(client, "interview-owner@example.com", "Interview Org")
    other, _ = _register(client, "interview-other@example.com", "Other Interview Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)

    created = _create_session(client, owner, job_id, candidate_id)
    assert created.status_code == 201, created.text
    detail = created.json()
    assert detail["configuration_version"] == 2
    assert detail["resume_version_number"] == 1
    assert detail["interviewers"][0]["user_id"] == owner_profile["id"]
    assert detail["status"] == "draft"
    assert detail["interview_type"] == "technical"
    assert detail["difficulty"] == "standard"
    assert detail["competency_ids"] == []
    assert detail["max_follow_up_questions"] == 3

    session_id = detail["id"]
    listed = client.get("/api/v1/interviews", headers=owner)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == session_id
    updated = client.patch(
        f"/api/v1/interviews/{session_id}",
        headers=owner,
        json={"stage": "Panel interview", "notes": "Updated without changing snapshots"},
    )
    assert updated.status_code == 200
    assert updated.json()["stage"] == "Panel interview"
    assert updated.json()["configuration_id"] == detail["configuration_id"]
    assert client.get(f"/api/v1/interviews/{session_id}", headers=other).status_code == 404

    membership = db.query(Membership).filter_by(user_id=owner_profile["id"]).one()
    membership.role = Role.reviewer
    db.commit()
    assert _create_session(client, owner, job_id, candidate_id).status_code == 403


def test_interview_configuration_scopes_question_generation(client, synthetic_pdf):
    owner, _ = _register(client, "scope-owner@example.com", "Scoped Interview Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)
    criteria = client.get(f"/api/v1/jobs/{job_id}/criteria", headers=owner).json()["criteria"]
    python_criterion = next(item for item in criteria if item["name"] == "Python")

    created = client.post(
        "/api/v1/interviews",
        headers=owner,
        json={
            "job_id": job_id,
            "candidate_id": candidate_id,
            "stage": "Focused technical screen",
            "interview_type": "mixed",
            "difficulty": "advanced",
            "competency_ids": [python_criterion["id"]],
            "max_follow_up_questions": 2,
            "timezone": "Asia/Kolkata",
            "duration_minutes": 45,
            "interviewer_ids": [],
        },
    )
    assert created.status_code == 201, created.text
    session = created.json()
    assert session["interview_type"] == "mixed"
    assert session["difficulty"] == "advanced"
    assert session["competency_ids"] == [python_criterion["id"]]
    assert session["max_follow_up_questions"] == 2

    generated = client.post(
        f"/api/v1/interviews/{session['id']}/questions/generate", headers=owner
    )
    assert generated.status_code == 201
    detail = client.get(f"/api/v1/interviews/{session['id']}", headers=owner).json()
    assert [item["criterion_name"] for item in detail["questions"]] == ["Python"]

    invalid = client.patch(
        f"/api/v1/interviews/{session['id']}",
        headers=owner,
        json={"competency_ids": ["not-a-job-criterion"]},
    )
    assert invalid.status_code == 422


def test_interviewer_membership_validation(client, synthetic_pdf):
    owner, owner_profile = _register(client, "assign-owner@example.com", "Assignment Org")
    _, outsider_profile = _register(client, "assign-outsider@example.com", "Outsider Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)

    rejected = _create_session(
        client, owner, job_id, candidate_id, [outsider_profile["id"]]
    )
    assert rejected.status_code == 422
    created = _create_session(client, owner, job_id, candidate_id, [owner_profile["id"]])
    assert created.status_code == 201
    session_id = created.json()["id"]
    duplicate = client.post(
        f"/api/v1/interviews/{session_id}/interviewers",
        headers=owner,
        json={"user_id": owner_profile["id"], "assignment_role": "lead"},
    )
    assert duplicate.status_code == 409


def test_consent_question_history_and_ready_requirements(client, synthetic_pdf):
    owner, _ = _register(client, "consent-owner@example.com", "Consent Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)
    session = _create_session(client, owner, job_id, candidate_id).json()
    session_id = session["id"]

    generated = client.post(
        f"/api/v1/interviews/{session_id}/questions/generate", headers=owner
    )
    assert generated.status_code == 201
    questions = client.get(
        f"/api/v1/interviews/{session_id}/questions", headers=owner
    ).json()
    assert len(questions) == 2
    python_question = next(item for item in questions if item["criterion_name"] == "Python")
    kubernetes_question = next(
        item for item in questions if item["criterion_name"] == "Kubernetes"
    )
    assert python_question["supporting_evidence_ids"]
    assert "resume includes evidence" in python_question["original_text"]
    assert kubernetes_question["source_gap_state"] == "not_evidenced"
    assert "does not" not in kubernetes_question["original_text"].lower()
    assert "if applicable" in kubernetes_question["original_text"]

    assert (
        client.patch(
            f"/api/v1/interviews/{session_id}",
            headers=owner,
            json={"status": "ready"},
        ).status_code
        == 409
    )
    consent = client.post(
        f"/api/v1/interviews/{session_id}/consents",
        headers=owner,
        json={"notice_version": "phase-a-v1", "confirmation_method": "documented verbal"},
    )
    assert consent.status_code == 201
    for question in questions:
        edited_text = question["current_revision"]["question_text"]
        if question["id"] == python_question["id"]:
            edited_text += " Please include measurable impact."
        revised = client.patch(
            f"/api/v1/interviews/{session_id}/questions/{question['id']}",
            headers=owner,
            json={
                "question_text": edited_text,
                "status": "approved",
                "change_note": "Recruiter approval",
            },
        )
        assert revised.status_code == 200
    ready = client.patch(
        f"/api/v1/interviews/{session_id}", headers=owner, json={"status": "ready"}
    )
    assert ready.status_code == 200
    updated_question = next(
        item for item in ready.json()["questions"] if item["id"] == python_question["id"]
    )
    assert updated_question["original_text"] == python_question["original_text"]
    assert len(updated_question["revisions"]) == 2
    assert updated_question["current_revision"]["status"] == "approved"

    revoked = client.post(
        f"/api/v1/interviews/{session_id}/consents/{consent.json()['id']}/revoke",
        headers=owner,
        json={"reason": "Candidate withdrew synthetic consent"},
    )
    assert revoked.status_code == 200
    final = client.get(f"/api/v1/interviews/{session_id}", headers=owner).json()
    assert final["active_consent"] is False
    assert final["status"] == "prepared"
    assert final["consents"][0]["revocation_reason"] == "Candidate withdrew synthetic consent"


def test_assessment_run_is_reproducible_and_idempotent(client, synthetic_pdf):
    owner, _ = _register(client, "run-owner@example.com", "Run Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)
    session_id = _create_session(client, owner, job_id, candidate_id).json()["id"]

    first = client.post(
        f"/api/v1/interviews/{session_id}/questions/generate", headers=owner
    )
    second = client.post(
        f"/api/v1/interviews/{session_id}/questions/generate", headers=owner
    )
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert first.json()["input_checksum"] == second.json()["input_checksum"]
    detail = client.get(f"/api/v1/interviews/{session_id}", headers=owner).json()
    assert len(detail["assessment_runs"]) == 1
    assert len(detail["questions"]) == 2


class _FakeProvider:
    name = "gemini"
    model_name = "mock-gemini"

    def __init__(self, questions=None, error=None):
        self.questions = questions
        self.error = error

    def generate(self, plan):
        if self.error:
            raise self.error
        return ProviderResult(
            output=GeneratedQuestionSet(questions=self.questions),
            provider_name=self.name,
            model_name=self.model_name,
            latency_ms=12,
            input_tokens=10,
            output_tokens=20,
        )


def _generated(criterion_id, evidence_ids, state=EvidenceState.demonstrated):
    return GeneratedQuestion(
        criterion_id=criterion_id,
        question_text="Please explain the specific implementation decisions you made.",
        question_type="technical",
        purpose="Verify job-relevant evidence",
        expected_evidence_type="specific_example",
        source_gap_state=state,
        supporting_evidence_ids=evidence_ids,
        generation_rationale="Grounded in the authorized snapshot",
    )


def test_gemini_disabled_and_provider_availability(client, synthetic_pdf):
    owner, _ = _register(client, "disabled-owner@example.com", "Disabled Gemini Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)
    session_id = _create_session(client, owner, job_id, candidate_id).json()["id"]
    availability = client.get("/api/v1/interviews/providers", headers=owner)
    assert availability.status_code == 200
    assert availability.json()["gemini_enabled"] is False
    response = client.post(
        f"/api/v1/interviews/{session_id}/questions/generate",
        headers=owner,
        json={"provider": "gemini"},
    )
    assert response.status_code == 409


def test_provider_ids_are_validated_and_fallback_is_recorded(client, db, synthetic_pdf):
    owner, _ = _register(client, "provider-owner@example.com", "Provider Validation Org")
    job_id, candidate_id = _foundation(client, owner, synthetic_pdf)
    session_id = _create_session(client, owner, job_id, candidate_id).json()["id"]
    session = db.scalar(select(InterviewSession).where(InterviewSession.id == session_id))
    criterion = session.configuration.criteria[0]
    with pytest.raises(Exception, match="invalid criterion ID"):
        generate_questions(
            db,
            session=session,
            actor_id=session.created_by,
            provider_name="gemini",
            question_count=1,
            provider=_FakeProvider([_generated("unknown", [], EvidenceState.demonstrated)]),
        )
    with pytest.raises(Exception, match="invalid evidence ID"):
        generate_questions(
            db,
            session=session,
            actor_id=session.created_by,
            provider_name="gemini",
            question_count=1,
            provider=_FakeProvider(
                [_generated(criterion.id, ["cross-tenant-or-unknown"], EvidenceState.demonstrated)]
            ),
        )

    run = generate_questions(
        db,
        session=session,
        actor_id=session.created_by,
        provider_name="gemini",
        question_count=1,
        fallback_to_deterministic=True,
        provider=_FakeProvider(error=QuestionProviderError("synthetic outage")),
    )
    assert run.requested_provider == "gemini"
    assert run.provider_name == "deterministic"
    assert run.fallback_reason == "synthetic outage"
    assert run.output_checksum
    assert run.validation_status == "valid"
    assert criterion.id == run.questions[0].criterion_id
