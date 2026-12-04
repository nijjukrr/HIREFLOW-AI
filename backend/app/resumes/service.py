from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import PurePosixPath

from celery import Task
from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import (
    Candidate,
    CandidateProfileVersion,
    EvidenceSpan,
    ResumeProcessingEvent,
    ResumeStatus,
    ResumeVersion,
)
from backend.app.db.session import SessionLocal
from backend.app.execution_audit import finish_execution, start_execution
from backend.app.resumes.extraction import extract_candidate_profile, iter_profile_evidence
from backend.app.resumes.parsers import ResumeParseError, parse_resume
from backend.app.resumes.storage import PrivateFileStorage


def storage_key_for(
    organization_id: str, resume_version_id: str, content_hash: str, extension: str
) -> str:
    return str(
        PurePosixPath(organization_id) / content_hash[:2] / resume_version_id / f"source{extension}"
    )


def add_event(version: ResumeVersion, status: ResumeStatus, message: str) -> None:
    version.events.append(
        ResumeProcessingEvent(
            organization_id=version.organization_id,
            status=status,
            attempt=version.attempt_count,
            message=message[:500],
        )
    )


def process_resume_version(
    db: Session, resume_version_id: str, storage: PrivateFileStorage | None = None
) -> CandidateProfileVersion:
    version = db.get(ResumeVersion, resume_version_id)
    if version is None:
        raise LookupError("Resume version not found")
    if version.status == ResumeStatus.completed and version.profiles:
        return version.profiles[-1]
    version.attempt_count += 1
    version.status = ResumeStatus.processing
    version.error_code = None
    version.last_error = None
    add_event(version, ResumeStatus.processing, "Resume processing started")
    db.commit()

    private_storage = storage or PrivateFileStorage()
    content = private_storage.read(version.storage_key)
    parsed = parse_resume(content, version.media_type)
    profile_data = extract_candidate_profile(parsed)
    profile = CandidateProfileVersion(
        organization_id=version.organization_id,
        candidate_id=version.candidate_id,
        resume_version_id=version.id,
        schema_version=profile_data.schema_version,
        extractor_name="deterministic-evidence-extractor-v1",
        profile_data=profile_data.model_dump(mode="json"),
    )
    db.add(profile)
    db.flush()
    for field_path, reference, uncertainty in iter_profile_evidence(profile_data):
        db.add(
            EvidenceSpan(
                organization_id=version.organization_id,
                resume_version_id=version.id,
                profile_id=profile.id,
                field_path=field_path,
                page_number=reference.page_number,
                snippet=reference.snippet,
                start_offset=reference.start_offset,
                end_offset=reference.end_offset,
                uncertainty=uncertainty,
            )
        )
    candidate = db.get(Candidate, version.candidate_id)
    if profile_data.full_name:
        candidate.display_name = profile_data.full_name.value
    elif candidate.display_name == "Processing resume":
        candidate.display_name = "Unnamed candidate"
    version.page_count = len(parsed.pages)
    version.status = ResumeStatus.completed
    version.processed_at = datetime.now(UTC)
    add_event(version, ResumeStatus.completed, "Resume profile extraction completed")
    db.commit()
    db.refresh(profile)
    return profile


def _record_failure(
    db: Session, version: ResumeVersion, code: str, message: str, final: bool
) -> None:
    version.error_code = code
    version.last_error = message[:500]
    version.status = ResumeStatus.failed if final else ResumeStatus.queued
    event_message = message if final else "Processing failed; a bounded retry was queued"
    add_event(version, version.status, event_message)
    if final:
        version.processed_at = datetime.now(UTC)
    db.commit()


def _safe_error(exc: Exception) -> tuple[str, str, bool]:
    if isinstance(exc, ResumeParseError):
        return exc.code, str(exc), True
    if isinstance(exc, ValidationError):
        return "schema_validation_failed", "Extracted data did not match the profile schema", True
    if isinstance(exc, FileNotFoundError):
        return "storage_unavailable", "The private resume file could not be read", False
    return "processing_error", "Resume processing failed unexpectedly", False


def run_eager_pipeline(
    db: Session, resume_version_id: str, storage: PrivateFileStorage | None = None
) -> None:
    while True:
        try:
            process_resume_version(db, resume_version_id, storage)
            return
        except Exception as exc:
            db.rollback()
            version = db.get(ResumeVersion, resume_version_id)
            code, message, permanent = _safe_error(exc)
            final = permanent or version.attempt_count >= version.max_attempts
            _record_failure(db, version, code, message, final)
            if final:
                return


def run_worker_attempt(resume_version_id: str, task: Task) -> dict[str, str]:
    with SessionLocal() as db:
        version = db.get(ResumeVersion, resume_version_id)
        execution = (
            start_execution(
                db,
                organization_id=version.organization_id,
                workflow_type="resume_ingestion",
                workflow_name="Resume parsing and profile extraction",
                actor_type="system",
                actor_id=None,
                correlation_id=getattr(task.request, "id", None),
                related_entities={"resume_version_id": resume_version_id},
                retry_count=int(getattr(task.request, "retries", 0)),
            )
            if version is not None
            else None
        )
        if execution is not None:
            db.commit()
        try:
            process_resume_version(db, resume_version_id)
            if execution is not None:
                finish_execution(db, execution, succeeded=True)
                db.commit()
            return {"resume_version_id": resume_version_id, "status": "completed"}
        except Exception as exc:
            db.rollback()
            version = db.get(ResumeVersion, resume_version_id)
            if version is None:
                return {"resume_version_id": resume_version_id, "status": "not_found"}
            code, message, permanent = _safe_error(exc)
            final = permanent or version.attempt_count >= version.max_attempts
            _record_failure(db, version, code, message, final)
            if execution is not None:
                finish_execution(
                    db,
                    execution,
                    succeeded=False,
                    failure_category=code,
                    error=exc,
                    details={"retry_queued": not final},
                )
                db.commit()
            if not final:
                task.apply_async(
                    args=[resume_version_id],
                    countdown=min(60, 5 * (2 ** max(version.attempt_count - 1, 0))),
                )
            return {
                "resume_version_id": resume_version_id,
                "status": "failed" if final else "retry_queued",
            }


def enqueue_resume_processing(
    db: Session,
    resume_version_id: str,
    storage: PrivateFileStorage | None = None,
    dispatch: Callable[[str], object] | None = None,
) -> None:
    settings = get_settings()
    if settings.task_always_eager:
        run_eager_pipeline(db, resume_version_id, storage)
        return
    if dispatch is None:
        from backend.app.tasks import process_resume_task

        dispatch = process_resume_task.delay
    dispatch(resume_version_id)
