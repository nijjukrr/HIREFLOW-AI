from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.db.models import Job, Role
from backend.app.evaluations.criteria import tenant_job_or_404
from backend.app.schemas.jobs import JobCreate, JobResponse, JobUpdate

router = APIRouter(prefix="/jobs", tags=["jobs"])
JobEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]


@router.get("", response_model=list[JobResponse])
def list_jobs(principal: CurrentPrincipal, db: DbSession) -> list[Job]:
    return list(
        db.scalars(
            select(Job)
            .where(Job.organization_id == principal.organization_id)
            .order_by(Job.created_at.desc())
        )
    )


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(payload: JobCreate, principal: JobEditor, db: DbSession) -> Job:
    job = Job(
        **payload.model_dump(),
        organization_id=principal.organization_id,
        created_by=principal.user.id,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: str, principal: CurrentPrincipal, db: DbSession) -> Job:
    return tenant_job_or_404(db, job_id, principal.organization_id)


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: str, payload: JobUpdate, principal: JobEditor, db: DbSession
) -> Job:
    job = tenant_job_or_404(db, job_id, principal.organization_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, key, value)
    db.commit()
    db.refresh(job)
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, principal: JobEditor, db: DbSession) -> None:
    job = tenant_job_or_404(db, job_id, principal.organization_id)
    db.delete(job)
    db.commit()

