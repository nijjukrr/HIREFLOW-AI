from sqlalchemy import event

from backend.app.db.models import (
    Candidate,
    Organization,
    ResumeDocument,
    ResumeStatus,
    ResumeVersion,
    User,
)


def _register(client, email: str, org: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Test Owner",
            "organization_name": org,
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_list_candidates_avoids_n_plus_one_and_isolates_tenants(client, db):
    token = _register(client, "owner1@example.com", "Org One")
    other_token = _register(client, "owner2@example.com", "Org Two")

    org1 = db.query(Organization).filter_by(name="Org One").one()
    org2 = db.query(Organization).filter_by(name="Org Two").one()
    user1 = db.query(User).filter_by(email="owner1@example.com").one()
    user2 = db.query(User).filter_by(email="owner2@example.com").one()

    for idx in range(5):
        cand = Candidate(
            organization_id=org1.id,
            display_name=f"Candidate {idx}",
            created_by=user1.id,
        )
        db.add(cand)
        db.flush()
        doc = ResumeDocument(organization_id=org1.id, candidate_id=cand.id)
        db.add(doc)
        db.flush()
        db.add(
            ResumeVersion(
                organization_id=org1.id,
                document_id=doc.id,
                candidate_id=cand.id,
                version_number=1,
                original_filename=f"c{idx}.pdf",
                media_type="application/pdf",
                size_bytes=128,
                content_hash=f"hash-org1-{idx}",
                storage_key=f"org1/c{idx}.pdf",
                status=ResumeStatus.completed,
                attempt_count=1,
                max_attempts=3,
                uploaded_by=user1.id,
            )
        )

    other_cand = Candidate(
        organization_id=org2.id,
        display_name="Other Org Candidate",
        created_by=user2.id,
    )
    db.add(other_cand)
    db.flush()
    other_doc = ResumeDocument(organization_id=org2.id, candidate_id=other_cand.id)
    db.add(other_doc)
    db.flush()
    db.add(
        ResumeVersion(
            organization_id=org2.id,
            document_id=other_doc.id,
            candidate_id=other_cand.id,
            version_number=1,
            original_filename="other.pdf",
            media_type="application/pdf",
            size_bytes=128,
            content_hash="hash-org2-0",
            storage_key="org2/other.pdf",
            status=ResumeStatus.completed,
            attempt_count=1,
            max_attempts=3,
            uploaded_by=user2.id,
        )
    )
    db.commit()

    queries: list[str] = []

    def count_queries(_conn, _cursor, statement, _parameters, _context, _executemany):
        if statement.lstrip().upper().startswith("SELECT"):
            queries.append(statement)

    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", count_queries)
    try:
        response = client.get(
            "/api/v1/candidates",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        event.remove(engine, "before_cursor_execute", count_queries)

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 5
    assert all(item["display_name"] != "Other Org Candidate" for item in data)
    # 2 queries for get_current_principal (membership + user) + 1 joined query for list_candidates
    assert len(queries) <= 3

    other_resp = client.get(
        "/api/v1/candidates",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert other_resp.status_code == 200
    assert [item["display_name"] for item in other_resp.json()] == ["Other Org Candidate"]
