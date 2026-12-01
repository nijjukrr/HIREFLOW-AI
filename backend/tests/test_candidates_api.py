from sqlalchemy import select

from backend.app.db.models import Membership, ResumeStatus, ResumeVersion, Role
from backend.app.resumes.service import run_eager_pipeline
from backend.app.resumes.storage import PrivateFileStorage


def upload_pdf(client, headers, content, candidate_id=None):
    data = {"candidate_id": candidate_id} if candidate_id else {}
    return client.post(
        "/api/v1/candidates/resumes",
        headers=headers,
        data=data,
        files={"file": ("synthetic-resume.pdf", content, "application/pdf")},
    )


def test_upload_to_profile_end_to_end(registered_client, synthetic_pdf):
    client, headers = registered_client
    uploaded = upload_pdf(client, headers, synthetic_pdf)
    assert uploaded.status_code == 202
    assert uploaded.json()["status"] == "completed"
    candidate = client.get(
        f"/api/v1/candidates/{uploaded.json()['candidate_id']}", headers=headers
    )
    assert candidate.status_code == 200
    body = candidate.json()
    assert body["display_name"] == "Alex Morgan"
    assert [item["name"] for item in body["profile"]["skills"]] == [
        "Python",
        "FastAPI",
        "PostgreSQL",
    ]
    assert body["profile"]["experience"][0]["evidence"]["page_number"] == 2
    assert body["resume_history"][0]["status"] == "completed"
    assert [event["status"] for event in body["resume_history"][0]["events"]] == [
        "queued",
        "processing",
        "completed",
    ]


def test_docx_upload_to_profile_end_to_end(registered_client, synthetic_docx):
    client, headers = registered_client
    response = client.post(
        "/api/v1/candidates/resumes",
        headers=headers,
        files={
            "file": (
                "synthetic-resume.docx",
                synthetic_docx,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    detail = client.get(
        f"/api/v1/candidates/{response.json()['candidate_id']}", headers=headers
    ).json()
    assert response.status_code == 202
    assert detail["profile"]["full_name"]["value"] == "Jamie Rivera"
    assert detail["profile"]["skills"][0]["evidence"]["source_kind"] == "docx_logical_page"


def test_duplicate_detection_and_resume_versioning(
    registered_client, synthetic_pdf, synthetic_docx
):
    client, headers = registered_client
    first = upload_pdf(client, headers, synthetic_pdf)
    duplicate = upload_pdf(client, headers, synthetic_pdf)
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "duplicate_resume"
    second = client.post(
        "/api/v1/candidates/resumes",
        headers=headers,
        data={"candidate_id": first.json()["candidate_id"]},
        files={
            "file": (
                "updated.docx",
                synthetic_docx,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert second.status_code == 202
    assert second.json()["version_number"] == 2


def test_candidate_tenant_isolation(client, synthetic_pdf):
    def register(email, org):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "correct-horse-battery-staple",
                "full_name": "Tenant Owner",
                "organization_name": org,
            },
        )
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    first = register("candidate-first@example.com", "Candidate First")
    second = register("candidate-second@example.com", "Candidate Second")
    uploaded = upload_pdf(client, first, synthetic_pdf)
    candidate_id = uploaded.json()["candidate_id"]
    assert client.get(f"/api/v1/candidates/{candidate_id}", headers=second).status_code == 404
    assert client.get("/api/v1/candidates", headers=second).json() == []


def test_reviewer_cannot_upload_resume(registered_client, db, synthetic_pdf):
    client, headers = registered_client
    membership = db.scalar(select(Membership))
    membership.role = Role.reviewer
    db.commit()
    assert upload_pdf(client, headers, synthetic_pdf).status_code == 403


def test_bounded_background_failure_is_visible(registered_client, db, synthetic_pdf):
    client, headers = registered_client
    uploaded = upload_pdf(client, headers, synthetic_pdf)
    version = db.get(ResumeVersion, uploaded.json()["resume_version_id"])
    PrivateFileStorage().delete(version.storage_key)
    version.status = ResumeStatus.queued
    version.attempt_count = 0
    db.commit()
    run_eager_pipeline(db, version.id)
    db.refresh(version)
    assert version.status == ResumeStatus.failed
    assert version.attempt_count == version.max_attempts == 3
    assert version.error_code == "storage_unavailable"
    detail = client.get(
        f"/api/v1/candidates/{uploaded.json()['candidate_id']}", headers=headers
    ).json()
    assert detail["resume_history"][0]["last_error"] == "The private resume file could not be read"


def test_unsupported_upload_reports_validation_error(registered_client):
    client, headers = registered_client
    response = client.post(
        "/api/v1/candidates/resumes",
        headers=headers,
        files={"file": ("resume.txt", b"not a resume", "text/plain")},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_type"

