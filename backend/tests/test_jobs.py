from sqlalchemy import select

from backend.app.db.models import Membership, Role


def test_job_crud(registered_client):
    client, headers = registered_client
    created = client.post(
        "/api/v1/jobs",
        headers=headers,
        json={
            "title": "Senior Platform Engineer",
            "location": "Remote",
            "description": "Build reliable platform services for recruiting workflows.",
        },
    )
    assert created.status_code == 201
    job_id = created.json()["id"]
    assert client.get("/api/v1/jobs", headers=headers).json()[0]["id"] == job_id
    updated = client.patch(
        f"/api/v1/jobs/{job_id}", headers=headers, json={"status": "open"}
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "open"
    assert client.delete(f"/api/v1/jobs/{job_id}", headers=headers).status_code == 204


def test_jobs_are_isolated_by_organization(client):
    def register(email, organization):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": "correct-horse-battery-staple",
                "full_name": "Tenant Owner",
                "organization_name": organization,
            },
        )
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    first = register("first@example.com", "First Org")
    second = register("second@example.com", "Second Org")
    created = client.post(
        "/api/v1/jobs",
        headers=first,
        json={"title": "Private Role", "description": "Only the first tenant can see this role."},
    )
    job_id = created.json()["id"]
    assert client.get("/api/v1/jobs", headers=second).json() == []
    assert client.get(f"/api/v1/jobs/{job_id}", headers=second).status_code == 404


def test_reviewer_cannot_create_job(registered_client, db):
    client, headers = registered_client
    membership = db.scalar(select(Membership))
    membership.role = Role.reviewer
    db.commit()
    response = client.post(
        "/api/v1/jobs",
        headers=headers,
        json={"title": "Restricted Role", "description": "A reviewer cannot create this job."},
    )
    assert response.status_code == 403
