from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.core.config import get_settings
from backend.app.db.models import (
    Candidate,
    CandidateProfileVersion,
    ResumeDocument,
    ResumeProcessingEvent,
    ResumeStatus,
    ResumeVersion,
    Role,
    new_id,
)
from backend.app.resumes.service import enqueue_resume_processing, storage_key_for
from backend.app.resumes.storage import PrivateFileStorage
from backend.app.resumes.validation import ResumeValidationError, validate_resume_upload
from backend.app.schemas.resumes import (
    CandidateDetailResponse,
    CandidateProfileData,
    CandidateSummaryResponse,
    ProcessingEventResponse,
    ResumeUploadResponse,
    ResumeVersionResponse,
)

router = APIRouter(prefix="/candidates", tags=["candidates"])
ResumeEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]


def tenant_candidate_or_404(candidate_id: str, organization_id: str, db: DbSession) -> Candidate:
    candidate = db.scalar(
        select(Candidate).where(
            Candidate.id == candidate_id,
            Candidate.organization_id == organization_id,
        )
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return candidate


def version_response(version: ResumeVersion) -> ResumeVersionResponse:
    events = sorted(version.events, key=lambda item: item.created_at)
    return ResumeVersionResponse(
        id=version.id,
        version_number=version.version_number,
        original_filename=version.original_filename,
        media_type=version.media_type,
        size_bytes=version.size_bytes,
        status=version.status.value,
        attempt_count=version.attempt_count,
        max_attempts=version.max_attempts,
        page_count=version.page_count,
        error_code=version.error_code,
        last_error=version.last_error,
        created_at=version.created_at,
        processed_at=version.processed_at,
        events=[ProcessingEventResponse.model_validate(event) for event in events],
    )


@router.post(
    "/resumes", response_model=ResumeUploadResponse, status_code=status.HTTP_202_ACCEPTED
)
async def upload_resume(
    principal: ResumeEditor,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    candidate_id: Annotated[str | None, Form()] = None,
) -> ResumeUploadResponse:
    settings = get_settings()
    content = await file.read(settings.max_resume_size_bytes + 1)
    await file.close()
    try:
        validated = validate_resume_upload(file.filename, file.content_type, content)
    except ResumeValidationError as exc:
        raise HTTPException(
            status_code=422, detail={"code": exc.code, "message": str(exc)}
        ) from exc
    duplicate = db.scalar(
        select(ResumeVersion).where(
            ResumeVersion.organization_id == principal.organization_id,
            ResumeVersion.content_hash == validated.content_hash,
        )
    )
    if duplicate:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "duplicate_resume",
                "message": "This exact resume was already uploaded to the organization",
                "resume_version_id": duplicate.id,
                "candidate_id": duplicate.candidate_id,
            },
        )
    if candidate_id:
        candidate = tenant_candidate_or_404(candidate_id, principal.organization_id, db)
        document = db.scalar(
            select(ResumeDocument)
            .where(
                ResumeDocument.candidate_id == candidate.id,
                ResumeDocument.organization_id == principal.organization_id,
            )
            .order_by(ResumeDocument.created_at)
        )
        if document is None:
            document = ResumeDocument(
                organization_id=principal.organization_id, candidate_id=candidate.id
            )
            db.add(document)
            db.flush()
    else:
        candidate = Candidate(
            id=new_id(),
            organization_id=principal.organization_id,
            display_name="Processing resume",
            created_by=principal.user.id,
        )
        document = ResumeDocument(
            id=new_id(), organization_id=principal.organization_id, candidate_id=candidate.id
        )
        db.add_all([candidate, document])
        db.flush()
    current_version = db.scalar(
        select(func.max(ResumeVersion.version_number)).where(
            ResumeVersion.document_id == document.id
        )
    )
    version_id = new_id()
    storage_key = storage_key_for(
        principal.organization_id, version_id, validated.content_hash, validated.extension
    )
    version = ResumeVersion(
        id=version_id,
        organization_id=principal.organization_id,
        document_id=document.id,
        candidate_id=candidate.id,
        version_number=(current_version or 0) + 1,
        original_filename=validated.original_filename,
        media_type=validated.media_type,
        size_bytes=len(validated.content),
        content_hash=validated.content_hash,
        storage_key=storage_key,
        status=ResumeStatus.queued,
        max_attempts=settings.resume_max_attempts,
        uploaded_by=principal.user.id,
    )
    version.events.append(
        ResumeProcessingEvent(
            organization_id=principal.organization_id,
            status=ResumeStatus.queued,
            attempt=0,
            message="Resume accepted and queued for private processing",
        )
    )
    db.add(version)
    storage = PrivateFileStorage()
    try:
        storage.save(storage_key, validated.content)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        storage.delete(storage_key)
        raise HTTPException(
            status_code=409, detail="This resume was uploaded concurrently"
        ) from exc
    except Exception:
        db.rollback()
        storage.delete(storage_key)
        raise
    enqueue_resume_processing(db, version.id, storage)
    db.refresh(version)
    return ResumeUploadResponse(
        candidate_id=candidate.id,
        resume_version_id=version.id,
        version_number=version.version_number,
        status=version.status.value,
    )


@router.get("", response_model=list[CandidateSummaryResponse])
def list_candidates(principal: CurrentPrincipal, db: DbSession) -> list[CandidateSummaryResponse]:
    latest_versions = (
        select(
            ResumeVersion.candidate_id,
            func.max(ResumeVersion.version_number).label("max_version"),
        )
        .where(ResumeVersion.organization_id == principal.organization_id)
        .group_by(ResumeVersion.candidate_id)
        .subquery()
    )
    rows = db.execute(
        select(Candidate, ResumeVersion)
        .join(latest_versions, Candidate.id == latest_versions.c.candidate_id)
        .join(
            ResumeVersion,
            (ResumeVersion.candidate_id == latest_versions.c.candidate_id)
            & (ResumeVersion.version_number == latest_versions.c.max_version)
            & (ResumeVersion.organization_id == principal.organization_id),
        )
        .where(Candidate.organization_id == principal.organization_id)
        .order_by(Candidate.updated_at.desc())
    ).all()
    return [
        CandidateSummaryResponse(
            id=candidate.id,
            display_name=candidate.display_name,
            status=latest.status.value,
            resume_version=latest.version_number,
            updated_at=candidate.updated_at,
        )
        for candidate, latest in rows
    ]


@router.get("/{candidate_id}", response_model=CandidateDetailResponse)
def get_candidate(
    candidate_id: str, principal: CurrentPrincipal, db: DbSession
) -> CandidateDetailResponse:
    candidate = tenant_candidate_or_404(candidate_id, principal.organization_id, db)
    versions = list(
        db.scalars(
            select(ResumeVersion)
            .where(
                ResumeVersion.candidate_id == candidate.id,
                ResumeVersion.organization_id == principal.organization_id,
            )
            .order_by(ResumeVersion.version_number.desc())
        )
    )
    profile_row = db.scalar(
        select(CandidateProfileVersion)
        .where(
            CandidateProfileVersion.candidate_id == candidate.id,
            CandidateProfileVersion.organization_id == principal.organization_id,
        )
        .order_by(CandidateProfileVersion.created_at.desc())
    )
    profile = (
        CandidateProfileData.model_validate(profile_row.profile_data) if profile_row else None
    )
    return CandidateDetailResponse(
        id=candidate.id,
        display_name=candidate.display_name,
        created_at=candidate.created_at,
        updated_at=candidate.updated_at,
        profile=profile,
        resume_history=[version_response(version) for version in versions],
    )

