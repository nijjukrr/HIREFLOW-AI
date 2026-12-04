from backend.app.db.models import Membership
from backend.app.execution_audit import finish_execution, safe_details, start_execution


def test_execution_lifecycle_correlation_filters_and_redaction(registered_client, db):
    client, headers = registered_client
    membership = db.query(Membership).one()
    execution = start_execution(
        db,
        organization_id=membership.organization_id,
        workflow_type="synthetic_test",
        workflow_name="Synthetic execution",
        actor_type="user",
        actor_id=membership.user_id,
        correlation_id="request-safe-123",
        related_entities={"job_id": "job-safe", "access_token": "never-store-this"},
        provider_name="deterministic",
        model_name="rules-v1",
    )
    finish_execution(
        db,
        execution,
        succeeded=False,
        failure_category="validation",
        error=RuntimeError("Synthetic safe failure"),
        details={"prompt": "private content", "retry_queued": False},
    )
    db.commit()
    page = client.get(
        "/api/v1/execution-audit?status=failed&search=request-safe-123&limit=10", headers=headers
    )
    assert page.status_code == 200
    item = page.json()["items"][0]
    assert item["id"] == execution.id
    assert item["related_entities"]["access_token"] == "[redacted]"
    assert item["error_summary"] == "Synthetic safe failure"
    assert item["events"][-1]["safe_details"]["prompt"] == "[redacted]"
    detail = client.get(f"/api/v1/execution-audit/{execution.id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["correlation_id"] == "request-safe-123"


def test_execution_pagination_date_validation_and_tenant_isolation(registered_client, db):
    client, first_headers = registered_client
    membership = db.query(Membership).one()
    execution = start_execution(
        db,
        organization_id=membership.organization_id,
        workflow_type="test",
        workflow_name="Tenant execution",
        actor_type="system",
        actor_id=None,
        correlation_id=None,
        related_entities={},
    )
    finish_execution(db, execution, succeeded=True)
    db.commit()
    invalid = client.get("/api/v1/execution-audit?limit=101", headers=first_headers)
    assert invalid.status_code == 422
    second = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other-audit@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "Other Owner",
            "organization_name": "Other Audit Org",
        },
    )
    second_headers = {"Authorization": f"Bearer {second.json()['access_token']}"}
    hidden = client.get(f"/api/v1/execution-audit/{execution.id}", headers=second_headers)
    assert hidden.status_code == 404
    page = client.get("/api/v1/execution-audit", headers=second_headers)
    assert page.json()["total"] == 0


def test_safe_details_only_keeps_bounded_scalar_metadata():
    assert safe_details({"audio": "raw", "count": 2, "nested": {"secret": "x"}}) == {
        "audio": "[redacted]",
        "count": 2,
    }
