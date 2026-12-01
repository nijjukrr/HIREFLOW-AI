import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import (
    EvaluationConfiguration,
    EvaluationCriterion,
    Job,
    new_id,
)
from backend.app.schemas.evaluations import (
    CriteriaConfigurationResponse,
    CriterionPayload,
    CriterionResponse,
)


def tenant_job_or_404(db: Session, job_id: str, organization_id: str) -> Job:
    job = db.scalar(select(Job).where(Job.id == job_id, Job.organization_id == organization_id))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def latest_configuration(
    db: Session, job_id: str, organization_id: str
) -> EvaluationConfiguration | None:
    return db.scalar(
        select(EvaluationConfiguration)
        .where(
            EvaluationConfiguration.job_id == job_id,
            EvaluationConfiguration.organization_id == organization_id,
        )
        .order_by(EvaluationConfiguration.version.desc())
    )


def _criterion_payload(criterion: EvaluationCriterion) -> dict[str, object]:
    return {
        "name": criterion.name,
        "description": criterion.description,
        "category": criterion.category,
        "weight": criterion.weight,
        "is_required": criterion.is_required,
        "terms": criterion.terms,
        "related_terms": criterion.related_terms,
        "minimum_years": criterion.minimum_years,
    }


def _validate_total(criteria: list[tuple[str, CriterionPayload]]) -> None:
    total = sum(item.weight for _, item in criteria)
    if total > 100.000001:
        raise HTTPException(status_code=422, detail="Criterion weights cannot total more than 100")


def _checksum(criteria: list[tuple[str, CriterionPayload]]) -> str:
    payload = [
        {"criterion_key": key, **item.model_dump(mode="json")}
        for key, item in sorted(criteria, key=lambda pair: pair[0])
    ]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def create_configuration_version(
    db: Session,
    *,
    job: Job,
    actor_id: str,
    criteria: list[tuple[str, CriterionPayload]],
) -> EvaluationConfiguration:
    _validate_total(criteria)
    previous = latest_configuration(db, job.id, job.organization_id)
    configuration = EvaluationConfiguration(
        organization_id=job.organization_id,
        job_id=job.id,
        version=(previous.version if previous else 0) + 1,
        checksum=_checksum(criteria),
        created_by=actor_id,
    )
    for criterion_key, item in criteria:
        configuration.criteria.append(
            EvaluationCriterion(
                organization_id=job.organization_id,
                criterion_key=criterion_key,
                **item.model_dump(),
            )
        )
    db.add(configuration)
    db.commit()
    db.refresh(configuration)
    return configuration


def add_criterion(
    db: Session, *, job: Job, actor_id: str, payload: CriterionPayload
) -> EvaluationConfiguration:
    current = latest_configuration(db, job.id, job.organization_id)
    criteria = (
        [
            (item.criterion_key, CriterionPayload(**_criterion_payload(item)))
            for item in current.criteria
        ]
        if current
        else []
    )
    criteria.append((new_id(), payload))
    return create_configuration_version(db, job=job, actor_id=actor_id, criteria=criteria)


def update_criterion(
    db: Session,
    *,
    job: Job,
    actor_id: str,
    criterion_key: str,
    changes: dict[str, object],
) -> EvaluationConfiguration:
    current = latest_configuration(db, job.id, job.organization_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Evaluation criterion not found")
    criteria: list[tuple[str, CriterionPayload]] = []
    found = False
    for item in current.criteria:
        values = _criterion_payload(item)
        if item.criterion_key == criterion_key:
            values.update(changes)
            found = True
        criteria.append((item.criterion_key, CriterionPayload(**values)))
    if not found:
        raise HTTPException(status_code=404, detail="Evaluation criterion not found")
    return create_configuration_version(db, job=job, actor_id=actor_id, criteria=criteria)


def delete_criterion(
    db: Session, *, job: Job, actor_id: str, criterion_key: str
) -> EvaluationConfiguration:
    current = latest_configuration(db, job.id, job.organization_id)
    if current is None:
        raise HTTPException(status_code=404, detail="Evaluation criterion not found")
    criteria = [
        (item.criterion_key, CriterionPayload(**_criterion_payload(item)))
        for item in current.criteria
        if item.criterion_key != criterion_key
    ]
    if len(criteria) == len(current.criteria):
        raise HTTPException(status_code=404, detail="Evaluation criterion not found")
    if not criteria:
        raise HTTPException(status_code=409, detail="A job must retain at least one criterion")
    return create_configuration_version(db, job=job, actor_id=actor_id, criteria=criteria)


def configuration_response(
    configuration: EvaluationConfiguration,
) -> CriteriaConfigurationResponse:
    total = sum(item.weight for item in configuration.criteria)
    return CriteriaConfigurationResponse(
        id=configuration.id,
        job_id=configuration.job_id,
        version=configuration.version,
        checksum=configuration.checksum,
        total_weight=total,
        created_at=configuration.created_at,
        criteria=[
            CriterionResponse(
                id=item.criterion_key,
                name=item.name,
                description=item.description,
                category=item.category,
                weight=item.weight,
                normalized_weight=(item.weight / total * 100) if total else 0,
                is_required=item.is_required,
                terms=item.terms,
                related_terms=item.related_terms,
                minimum_years=item.minimum_years,
            )
            for item in configuration.criteria
        ],
    )
