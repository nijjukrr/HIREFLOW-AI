from sqlalchemy import func, select

from backend.app.db.models import (
    EvaluationExperiment,
    EvaluationExperimentEvent,
    EvaluationExperimentRun,
    Membership,
    Role,
)


def test_experiment_creation_execution_and_reproducibility(registered_client, db):
    client, headers = registered_client
    created = client.post(
        "/api/v1/evaluation-lab",
        headers=headers,
        json={
            "name": "Synthetic regression",
            "objective": "Verify deterministic evidence safeguards",
            "dataset_version": "evaluation-gold-v1",
            "providers": ["synthetic"],
            "configuration": {"device": "cpu"},
        },
    )
    assert created.status_code == 201, created.text
    experiment_id = created.json()["id"]
    executed = client.post(f"/api/v1/evaluation-lab/{experiment_id}/runs", headers=headers)
    assert executed.status_code == 201, executed.text
    result = executed.json()
    assert result["status"] == "completed"
    assert result["metrics"]["synthetic"]["benchmark_version"] == "evaluation-gold-v1"
    assert result["reproducibility"]["dataset_checksum"]
    assert db.scalar(select(func.count()).select_from(EvaluationExperiment)) == 1
    assert db.scalar(select(func.count()).select_from(EvaluationExperimentRun)) == 1
    assert db.scalar(select(func.count()).select_from(EvaluationExperimentEvent)) == 2


def test_model_loading_failure_is_persisted(registered_client, monkeypatch):
    client, headers = registered_client

    def fail(*_args, **_kwargs):
        raise RuntimeError("synthetic model loading failure")

    monkeypatch.setattr("backend.app.api.routes.evaluation_lab.default_embedding_provider", fail)
    created = client.post(
        "/api/v1/evaluation-lab",
        headers=headers,
        json={"name": "Unavailable model", "providers": ["bge"]},
    ).json()
    run = client.post(f"/api/v1/evaluation-lab/{created['id']}/runs", headers=headers)
    assert run.status_code == 201
    assert run.json()["status"] == "failed"
    assert run.json()["error_code"] == "model_execution_failed"


def test_invalid_configuration_is_rejected(registered_client):
    client, headers = registered_client
    response = client.post(
        "/api/v1/evaluation-lab",
        headers=headers,
        json={"name": "Duplicate providers", "providers": ["bge", "bge"]},
    )
    assert response.status_code == 422


def test_reviewer_cannot_create_or_execute(registered_client, db):
    client, headers = registered_client
    membership = db.scalar(select(Membership))
    membership.role = Role.reviewer
    db.commit()
    response = client.post(
        "/api/v1/evaluation-lab",
        headers=headers,
        json={"name": "Forbidden experiment", "providers": ["synthetic"]},
    )
    assert response.status_code == 403
