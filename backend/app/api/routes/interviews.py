from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.core.config import get_settings
from backend.app.db.models import (
    InterviewConsent,
    InterviewQuestion,
    InterviewQuestionRevision,
    InterviewQuestionStatus,
    InterviewSession,
    InterviewSessionInterviewer,
    InterviewStatus,
    Role,
)
from backend.app.interviews.service import (
    create_session,
    current_revision,
    detail_response,
    ensure_ready,
    generate_questions,
    question_response,
    revoke_consent,
    summary_response,
    tenant_session_or_404,
    valid_interviewer,
)
from backend.app.schemas.interviews import (
    AssessmentRunResponse,
    ConsentCreate,
    ConsentResponse,
    ConsentRevoke,
    InterviewCreate,
    InterviewDetailResponse,
    InterviewerAssignment,
    InterviewerResponse,
    InterviewQuestionResponse,
    InterviewSummaryResponse,
    InterviewUpdate,
    QuestionGenerationRequest,
    QuestionProviderAvailability,
    QuestionRevisionCreate,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])
InterviewEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]


@router.get("/providers", response_model=QuestionProviderAvailability)
def question_providers(principal: CurrentPrincipal) -> QuestionProviderAvailability:
    settings = get_settings()
    return QuestionProviderAvailability(
        gemini_enabled=settings.gemini_enabled,
        gemini_configured=bool(settings.gemini_api_key.strip() and settings.gemini_model.strip()),
        gemini_model=settings.gemini_model.strip() or None,
    )


@router.post("", response_model=InterviewDetailResponse, status_code=status.HTTP_201_CREATED)
def create_interview(
    payload: InterviewCreate, principal: InterviewEditor, db: DbSession
) -> InterviewDetailResponse:
    session = create_session(
        db,
        organization_id=principal.organization_id,
        actor_id=principal.user.id,
        **payload.model_dump(),
    )
    return detail_response(session)


@router.get("", response_model=list[InterviewSummaryResponse])
def list_interviews(
    principal: CurrentPrincipal,
    db: DbSession,
    candidate_id: str | None = None,
    job_id: str | None = None,
) -> list[InterviewSummaryResponse]:
    statement = select(InterviewSession).where(
        InterviewSession.organization_id == principal.organization_id
    )
    if candidate_id:
        statement = statement.where(InterviewSession.candidate_id == candidate_id)
    if job_id:
        statement = statement.where(InterviewSession.job_id == job_id)
    sessions = list(db.scalars(statement.order_by(InterviewSession.created_at.desc())))
    return [summary_response(item) for item in sessions]


@router.get("/{session_id}", response_model=InterviewDetailResponse)
def get_interview(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> InterviewDetailResponse:
    return detail_response(tenant_session_or_404(db, session_id, principal.organization_id))


@router.patch("/{session_id}", response_model=InterviewDetailResponse)
def update_interview(
    session_id: str,
    payload: InterviewUpdate,
    principal: InterviewEditor,
    db: DbSession,
) -> InterviewDetailResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one change is required")
    requested_status = changes.get("status")
    if requested_status == InterviewStatus.ready:
        ensure_ready(session)
    if requested_status == InterviewStatus.completed:
        ensure_ready(session)
        session.completed_at = datetime.now(UTC)
    for key, value in changes.items():
        setattr(session, key, value)
    db.commit()
    db.refresh(session)
    return detail_response(session)


@router.post(
    "/{session_id}/interviewers",
    response_model=InterviewerResponse,
    status_code=status.HTTP_201_CREATED,
)
def assign_interviewer(
    session_id: str,
    payload: InterviewerAssignment,
    principal: InterviewEditor,
    db: DbSession,
) -> InterviewerResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    user = valid_interviewer(db, user_id=payload.user_id, organization_id=principal.organization_id)
    if any(item.user_id == payload.user_id for item in session.interviewers):
        raise HTTPException(status_code=409, detail="Interviewer is already assigned")
    assignment = InterviewSessionInterviewer(
        organization_id=principal.organization_id,
        session_id=session.id,
        user_id=user.id,
        assignment_role=payload.assignment_role,
        assigned_by=principal.user.id,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return InterviewerResponse(
        id=assignment.id,
        user_id=user.id,
        full_name=user.full_name,
        assignment_role=assignment.assignment_role,
        created_at=assignment.created_at,
    )


@router.delete("/{session_id}/interviewers/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_interviewer(
    session_id: str,
    assignment_id: str,
    principal: InterviewEditor,
    db: DbSession,
) -> None:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    assignment = db.scalar(
        select(InterviewSessionInterviewer).where(
            InterviewSessionInterviewer.id == assignment_id,
            InterviewSessionInterviewer.session_id == session.id,
            InterviewSessionInterviewer.organization_id == principal.organization_id,
        )
    )
    if assignment is None:
        raise HTTPException(status_code=404, detail="Interviewer assignment not found")
    if len(session.interviewers) == 1:
        raise HTTPException(
            status_code=409, detail="An interview requires at least one interviewer"
        )
    db.delete(assignment)
    db.commit()


@router.post(
    "/{session_id}/consents",
    response_model=ConsentResponse,
    status_code=status.HTTP_201_CREATED,
)
def record_consent(
    session_id: str,
    payload: ConsentCreate,
    principal: InterviewEditor,
    db: DbSession,
) -> ConsentResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    if any(item.revoked_at is None for item in session.consents):
        raise HTTPException(status_code=409, detail="An active consent record already exists")
    consent = InterviewConsent(
        organization_id=principal.organization_id,
        session_id=session.id,
        consent_type=payload.consent_type,
        notice_version=payload.notice_version,
        confirmation_method=payload.confirmation_method,
        recorded_by=principal.user.id,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)
    return ConsentResponse.model_validate(consent)


@router.post("/{session_id}/consents/{consent_id}/revoke", response_model=ConsentResponse)
def revoke_interview_consent(
    session_id: str,
    consent_id: str,
    payload: ConsentRevoke,
    principal: InterviewEditor,
    db: DbSession,
) -> ConsentResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    consent = db.scalar(
        select(InterviewConsent).where(
            InterviewConsent.id == consent_id,
            InterviewConsent.session_id == session.id,
            InterviewConsent.organization_id == principal.organization_id,
        )
    )
    if consent is None:
        raise HTTPException(status_code=404, detail="Consent record not found")
    revoke_consent(consent, actor_id=principal.user.id, reason=payload.reason, session=session)
    db.commit()
    db.refresh(consent)
    return ConsentResponse.model_validate(consent)


@router.post(
    "/{session_id}/questions/generate",
    response_model=AssessmentRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def prepare_questions(
    session_id: str,
    principal: InterviewEditor,
    db: DbSession,
    payload: QuestionGenerationRequest | None = None,
) -> AssessmentRunResponse:
    payload = payload or QuestionGenerationRequest()
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    run = generate_questions(
        db,
        session=session,
        actor_id=principal.user.id,
        provider_name=payload.provider,
        question_count=payload.question_count,
        focus=payload.focus,
        fallback_to_deterministic=payload.fallback_to_deterministic,
    )
    return AssessmentRunResponse(
        id=run.id,
        configuration_id=run.configuration_id,
        resume_version_id=run.resume_version_id,
        evaluation_id=run.evaluation_id,
        engine_version=run.engine_version,
        input_checksum=run.input_checksum,
        output_checksum=run.output_checksum,
        requested_provider=run.requested_provider,
        provider_name=run.provider_name,
        model_name=run.model_name,
        prompt_template_version=run.prompt_template_version,
        output_schema_version=run.output_schema_version,
        generation_status=run.generation_status,
        validation_status=run.validation_status,
        latency_ms=run.latency_ms,
        input_tokens=run.input_tokens,
        output_tokens=run.output_tokens,
        fallback_reason=run.fallback_reason,
        created_at=run.created_at,
    )


@router.get("/{session_id}/questions", response_model=list[InterviewQuestionResponse])
def list_questions(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> list[InterviewQuestionResponse]:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    return [question_response(item) for item in sorted(session.questions, key=lambda q: q.position)]


@router.patch("/{session_id}/questions/{question_id}", response_model=InterviewQuestionResponse)
def revise_question(
    session_id: str,
    question_id: str,
    payload: QuestionRevisionCreate,
    principal: InterviewEditor,
    db: DbSession,
) -> InterviewQuestionResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    question = db.scalar(
        select(InterviewQuestion).where(
            InterviewQuestion.id == question_id,
            InterviewQuestion.session_id == session.id,
            InterviewQuestion.organization_id == principal.organization_id,
        )
    )
    if question is None:
        raise HTTPException(status_code=404, detail="Interview question not found")
    previous = current_revision(question)
    revision_number = question.current_revision_number + 1
    revision = InterviewQuestionRevision(
        organization_id=principal.organization_id,
        question_id=question.id,
        revision_number=revision_number,
        question_text=payload.question_text or previous.question_text,
        status=payload.status
        or (InterviewQuestionStatus.proposed if payload.question_text else previous.status),
        change_note=payload.change_note,
        edited_by=principal.user.id,
    )
    question.current_revision_number = revision_number
    db.add(revision)
    db.commit()
    db.refresh(question)
    return question_response(question)
