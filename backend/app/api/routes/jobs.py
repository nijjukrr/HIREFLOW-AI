from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.db.models import Job, Role
from backend.app.schemas.jobs import JobCreate, JobResponse, JobUpdate

router = APIRouter(prefix="/jobs", tags=["jobs"])
JobEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]


def tenant_job_or_404(job_id: str, organization_id: str, db: DbSession) -> Job:
    job = db.scalar(
        select(Job).where(Job.id == job_id, Job.organization_id == organization_id)
    )
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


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
    return tenant_job_or_404(job_id, principal.organization_id, db)


@router.patch("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: str, payload: JobUpdate, principal: JobEditor, db: DbSession
) -> Job:
    job = tenant_job_or_404(job_id, principal.organization_id, db)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(job, key, value)
    db.commit()
    db.refresh(job)
    return job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: str, principal: JobEditor, db: DbSession) -> None:
    job = tenant_job_or_404(job_id, principal.organization_id, db)
    db.delete(job)
    db.commit()

