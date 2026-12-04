import hashlib
import json
import time
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.db.models import (
    EvaluationExperiment,
    EvaluationExperimentEvent,
    EvaluationExperimentRun,
    ExperimentStatus,
    Role,
)
from backend.app.evaluations.benchmark import (
    BENCHMARK_VERSION,
    BenchmarkEmbedding,
    load_gold_set,
    run_benchmark,
)
from backend.app.evaluations.embedding import BGE_MODEL, MINILM_MODEL, default_embedding_provider
from backend.app.evaluations.model_comparison import run_model_comparison
from backend.app.execution_audit import finish_execution, start_execution
from backend.app.schemas.evaluation_lab import (
    EventResponse,
    ExperimentCreate,
    ExperimentResponse,
    RunResponse,
)

router = APIRouter(prefix="/evaluation-lab", tags=["evaluation lab"])
Editor = Annotated[Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))]


def _get(db, experiment_id, organization_id):
    item = db.scalar(
        select(EvaluationExperiment)
        .options(selectinload(EvaluationExperiment.runs), selectinload(EvaluationExperiment.events))
        .where(
            EvaluationExperiment.id == experiment_id,
            EvaluationExperiment.organization_id == organization_id,
        )
    )
    if item is None:
        raise HTTPException(404, "Experiment not found")
    return item


def _response(item):
    return ExperimentResponse(
        id=item.id,
        name=item.name,
        description=item.description,
        objective=item.objective,
        dataset_id=item.dataset_id,
        dataset_version=item.dataset_version,
        providers=item.providers,
        configuration=item.configuration,
        created_at=item.created_at,
        runs=[RunResponse.model_validate(run, from_attributes=True) for run in item.runs],
        events=[EventResponse.model_validate(event, from_attributes=True) for event in item.events],
    )


@router.post("", response_model=ExperimentResponse, status_code=status.HTTP_201_CREATED)
def create(payload: ExperimentCreate, request: Request, principal: Editor, db: DbSession):
    item = EvaluationExperiment(
        organization_id=principal.organization_id,
        created_by=principal.user.id,
        **payload.model_dump(),
    )
    db.add(item)
    db.flush()
    db.add(
        EvaluationExperimentEvent(
            organization_id=principal.organization_id,
            experiment_id=item.id,
            event_type="created",
            actor_id=principal.user.id,
            request_id=request.state.request_id,
            details={"dataset_version": item.dataset_version, "providers": item.providers},
        )
    )
    db.commit()
    return _response(_get(db, item.id, principal.organization_id))


@router.get("", response_model=list[ExperimentResponse])
def list_all(principal: CurrentPrincipal, db: DbSession):
    items = db.scalars(
        select(EvaluationExperiment)
        .options(selectinload(EvaluationExperiment.runs), selectinload(EvaluationExperiment.events))
        .where(EvaluationExperiment.organization_id == principal.organization_id)
        .order_by(EvaluationExperiment.created_at.desc())
    ).all()
    return [_response(item) for item in items]


@router.get("/{experiment_id}", response_model=ExperimentResponse)
def detail(experiment_id: str, principal: CurrentPrincipal, db: DbSession):
    return _response(_get(db, experiment_id, principal.organization_id))


@router.post("/{experiment_id}/runs", response_model=RunResponse, status_code=201)
def execute(experiment_id: str, request: Request, principal: Editor, db: DbSession):
    experiment = _get(db, experiment_id, principal.organization_id)
    if experiment.dataset_version != BENCHMARK_VERSION:
        raise HTTPException(422, "Unsupported dataset version")
    active = db.scalar(
        select(EvaluationExperimentRun).where(
            EvaluationExperimentRun.experiment_id == experiment.id,
            EvaluationExperimentRun.status == ExperimentStatus.running,
        )
    )
    if active:
        raise HTTPException(409, "Experiment already has an active run")
    now = datetime.now(UTC)
    started = time.perf_counter()
    run = EvaluationExperimentRun(
        organization_id=principal.organization_id,
        experiment_id=experiment.id,
        status=ExperimentStatus.running,
        provider_metadata={},
        metrics=None,
        result_artifact=None,
        reproducibility={
            "dataset_checksum": hashlib.sha256(
                json.dumps(load_gold_set(), sort_keys=True).encode()
            ).hexdigest(),
            "dataset_version": experiment.dataset_version,
            "configuration": experiment.configuration,
        },
        created_by=principal.user.id,
        started_at=now,
    )
    db.add(run)
    db.flush()
    execution = start_execution(
        db,
        organization_id=principal.organization_id,
        workflow_type="evaluation_experiment",
        workflow_name="Evaluation Lab benchmark",
        actor_type="user",
        actor_id=principal.user.id,
        correlation_id=request.state.request_id,
        related_entities={"experiment_id": experiment.id, "run_id": run.id},
        provider_name=",".join(experiment.providers),
    )
    try:
        providers = {
            name: (
                BenchmarkEmbedding()
                if name == "synthetic"
                else default_embedding_provider(
                    name,
                    BGE_MODEL if name == "bge" else MINILM_MODEL,
                    experiment.configuration.get("device", "cpu"),
                )
            )
            for name in experiment.providers
        }
        artifact = (
            run_model_comparison(providers, executed_at=now)
            if len(providers) > 1
            else {
                "dataset_version": experiment.dataset_version,
                "results": {next(iter(providers)): run_benchmark(next(iter(providers.values())))},
            }
        )
        run.provider_metadata = {
            name: {"model_id": provider.model_id, "dimensions": provider.dimensions}
            for name, provider in providers.items()
        }
        run.metrics = artifact["results"]
        run.result_artifact = artifact
        run.status = ExperimentStatus.completed
        finish_execution(db, execution, succeeded=True, details={"run_id": run.id})
    except Exception as exc:
        run.status = ExperimentStatus.failed
        run.error_code = "model_execution_failed"
        run.error_message = str(exc)[:500]
        finish_execution(
            db,
            execution,
            succeeded=False,
            failure_category="model_execution",
            error=exc,
            details={"run_id": run.id},
        )
    run.completed_at = datetime.now(UTC)
    run.latency_ms = round((time.perf_counter() - started) * 1000)
    db.add(
        EvaluationExperimentEvent(
            organization_id=principal.organization_id,
            experiment_id=experiment.id,
            event_type=run.status.value,
            actor_id=principal.user.id,
            request_id=request.state.request_id,
            details={"run_id": run.id},
        )
    )
    db.commit()
    db.refresh(run)
    return RunResponse.model_validate(run, from_attributes=True)
