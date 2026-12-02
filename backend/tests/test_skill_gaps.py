def _register(client, email: str, org: str) -> str:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Skill Gap Tester",
            "organization_name": org,
        },
    )
    assert res.status_code == 201
    return res.json()["access_token"]


def _setup_job_and_candidate(client, token: str, synthetic_pdf: bytes):
    job_res = client.post(
        "/api/v1/jobs",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Senior Python Engineer",
            "location": "Remote",
            "description": "Build FastAPI services with PostgreSQL and Kubernetes.",
        },
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    for payload in [
        {
            "name": "Python",
            "description": "Production Python experience",
            "category": "skill",
            "weight": 40,
            "is_required": True,
            "terms": ["Python"],
            "related_terms": [],
        },
        {
            "name": "Kubernetes",
            "description": "Container orchestration with Kubernetes",
            "category": "skill",
            "weight": 40,
            "is_required": True,
            "terms": ["Kubernetes"],
            "related_terms": ["Docker"],
        },
    ]:
        crit_res = client.post(
            f"/api/v1/jobs/{job_id}/criteria",
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
        assert crit_res.status_code == 201

    upload_res = client.post(
        "/api/v1/candidates/resumes",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("candidate.pdf", synthetic_pdf, "application/pdf")},
    )
    assert upload_res.status_code == 202
    candidate_id = upload_res.json()["candidate_id"]
    return job_id, candidate_id


def test_skill_gap_report_groups_terms_stale_review_and_isolation(client, synthetic_pdf):
    token = _register(client, "sg1@example.com", "SG Org One")
    other_token = _register(client, "sg2@example.com", "SG Org Two")

    job_id, candidate_id = _setup_job_and_candidate(client, token, synthetic_pdf)

    # Before evaluation -> 404
    missing_res = client.get(
        f"/api/v1/skill-gaps?job_id={job_id}&candidate_id={candidate_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert missing_res.status_code == 404

    eval_res = client.post(
        "/api/v1/evaluations",
        headers={"Authorization": f"Bearer {token}"},
        json={"job_id": job_id, "candidate_id": candidate_id},
    )
    assert eval_res.status_code == 201

    gap_res = client.get(
        f"/api/v1/skill-gaps?job_id={job_id}&candidate_id={candidate_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert gap_res.status_code == 200
    report = gap_res.json()
    assert report["is_stale"] is False
    assert "does not prove the candidate lacks the skill" in report["disclaimer"]
    assert report["summary"]["total_requirements"] == 2
    assert report["summary"]["demonstrated"] == 1
    assert report["summary"]["not_evidenced"] == 1
    assert report["summary"]["required_gaps_count"] == 1

    demo_item = report["groups"]["demonstrated"][0]
    assert demo_item["matched_terms"] == ["Python"]
    assert demo_item["missing_terms"] == []

    gap_item = report["groups"]["not_evidenced"][0]
    assert gap_item["missing_terms"] == ["Kubernetes"]

    # Recruiter review moves item to requires_human_verification while preserving original_state
    review_res = client.post(
        f"/api/v1/evaluations/{report['evaluation_id']}/assessments/{gap_item['assessment_id']}/reviews",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "corrected_state": "requires_human_verification",
            "marked_for_verification": True,
            "comment": "Verify container experience in screen.",
        },
    )
    assert review_res.status_code == 201

    updated_report = client.get(
        f"/api/v1/skill-gaps?job_id={job_id}&candidate_id={candidate_id}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert updated_report["summary"]["not_evidenced"] == 0
    assert updated_report["summary"]["requires_human_verification"] == 1
    reviewed_item = updated_report["groups"]["requires_human_verification"][0]
    assert reviewed_item["original_state"] == "not_evidenced"
    assert reviewed_item["effective_state"] == "requires_human_verification"

    # Updating criteria marks evaluation as stale
    update_crit = client.post(
        f"/api/v1/jobs/{job_id}/criteria",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "PostgreSQL",
            "description": "Relational database design",
            "category": "skill",
            "weight": 20,
            "is_required": False,
            "terms": ["PostgreSQL"],
            "related_terms": [],
        },
    )
    assert update_crit.status_code == 201
    stale_report = client.get(
        f"/api/v1/skill-gaps?job_id={job_id}&candidate_id={candidate_id}",
        headers={"Authorization": f"Bearer {token}"},
    ).json()
    assert stale_report["is_stale"] is True
    assert "Criteria updated" in stale_report["stale_reason"]

    # Cross-tenant isolation -> 404
    cross_res = client.get(
        f"/api/v1/skill-gaps?job_id={job_id}&candidate_id={candidate_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert cross_res.status_code == 404
