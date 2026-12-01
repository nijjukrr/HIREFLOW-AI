from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.db.models import Role
from backend.app.evaluations.criteria import (
    add_criterion,
    configuration_response,
    delete_criterion,
    latest_configuration,
    tenant_job_or_404,
    update_criterion,
)
from backend.app.schemas.evaluations import (
    CriteriaConfigurationResponse,
    CriterionPayload,
    CriterionUpdate,
)

router = APIRouter(prefix="/jobs/{job_id}/criteria", tags=["evaluation criteria"])
CriteriaEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]


@router.get("", response_model=CriteriaConfigurationResponse | None)
def get_criteria(
    job_id: str, principal: CurrentPrincipal, db: DbSession
) -> CriteriaConfigurationResponse | None:
    tenant_job_or_404(db, job_id, principal.organization_id)
    configuration = latest_configuration(db, job_id, principal.organization_id)
    return configuration_response(configuration) if configuration else None


@router.post("", response_model=CriteriaConfigurationResponse, status_code=status.HTTP_201_CREATED)
def create_criterion(
    job_id: str, payload: CriterionPayload, principal: CriteriaEditor, db: DbSession
) -> CriteriaConfigurationResponse:
    job = tenant_job_or_404(db, job_id, principal.organization_id)
    return configuration_response(
        add_criterion(db, job=job, actor_id=principal.user.id, payload=payload)
    )


@router.patch("/{criterion_id}", response_model=CriteriaConfigurationResponse)
def edit_criterion(
    job_id: str,
    criterion_id: str,
    payload: CriterionUpdate,
    principal: CriteriaEditor,
    db: DbSession,
) -> CriteriaConfigurationResponse:
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one change is required")
    job = tenant_job_or_404(db, job_id, principal.organization_id)
    return configuration_response(
        update_criterion(
            db,
            job=job,
            actor_id=principal.user.id,
            criterion_key=criterion_id,
            changes=changes,
        )
    )


@router.delete("/{criterion_id}", response_model=CriteriaConfigurationResponse)
def remove_criterion(
    job_id: str, criterion_id: str, principal: CriteriaEditor, db: DbSession
) -> CriteriaConfigurationResponse:
    job = tenant_job_or_404(db, job_id, principal.organization_id)
    return configuration_response(
        delete_criterion(db, job=job, actor_id=principal.user.id, criterion_key=criterion_id)
    )
