from backend.app import main


def test_liveness_is_dependency_independent(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_reports_dependency_failure_without_details(client, monkeypatch):
    monkeypatch.setattr(
        main,
        "dependency_readiness",
        lambda: (False, {"database": "unavailable", "redis": "ok", "storage": "ok"}),
    )
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": "unavailable", "redis": "ok", "storage": "ok"},
    }
