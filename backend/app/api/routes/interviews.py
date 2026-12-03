from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.core.config import get_settings
from backend.app.db.models import (
    AnswerFindingState,
    AnswerReviewDecision,
    EvaluationCriterion,
    InterviewAudioAsset,
    InterviewAudioEvent,
    InterviewAudioStatus,
    InterviewConsent,
    InterviewQuestion,
    InterviewQuestionRevision,
    InterviewQuestionStatus,
    InterviewSession,
    InterviewSessionInterviewer,
    InterviewStatus,
    InterviewTranscriptLink,
    InterviewTranscriptRevision,
    InterviewTranscriptSegment,
    InterviewTranscriptStatus,
    Role,
    new_id,
)
from backend.app.interviews.answer_evidence import (
    analyze_answer_evidence,
    build_answer_evidence_response,
    review_answer_finding,
)
from backend.app.interviews.audio import validate_wav_upload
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
from backend.app.interviews.summaries import (
    build_summary_wrapper_response,
    generate_interview_summary,
    revise_interview_summary,
)
from backend.app.interviews.transcription import (
    REDACTED_PLACEHOLDER,
    active_consent_for_session,
    audio_storage_key,
    enqueue_audio_transcription,
    purge_session_audio_and_redact_transcripts,
)
from backend.app.resumes.storage import PrivateFileStorage
from backend.app.schemas.interviews import (
    AnswerEvidenceAnalyzeRequest,
    AnswerEvidenceRunResponse,
    AnswerFindingReviewCreate,
    AnswerFindingReviewResponse,
    AssessmentRunResponse,
    AudioAssetResponse,
    ConsentCreate,
    ConsentResponse,
    ConsentRevoke,
    InterviewAnswerEvidenceResponse,
    InterviewCreate,
    InterviewDetailResponse,
    InterviewerAssignment,
    InterviewerResponse,
    InterviewQuestionResponse,
    InterviewSummaryGenerateRequest,
    InterviewSummaryResponse,
    InterviewSummaryRevisionCreate,
    InterviewSummaryWrapperResponse,
    InterviewTranscriptResponse,
    InterviewUpdate,
    QuestionGenerationRequest,
    QuestionProviderAvailability,
    QuestionRevisionCreate,
    TranscriptLinkCreate,
    TranscriptLinkResponse,
    TranscriptRevisionResponse,
    TranscriptSegmentResponse,
    TranscriptSegmentRevisionCreate,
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
    competency_ids = changes.get("competency_ids")
    if competency_ids is not None:
        available = {criterion.criterion_key for criterion in session.configuration.criteria}
        if competency_ids and not set(competency_ids).issubset(available):
            raise HTTPException(
                status_code=422, detail="Competency IDs must belong to job criteria"
            )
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
    session = tenant_session_or_404(
        db, session_id, principal.organization_id, for_update=True
    )
    consent = db.scalar(
        select(InterviewConsent)
        .where(
            InterviewConsent.id == consent_id,
            InterviewConsent.session_id == session.id,
            InterviewConsent.organization_id == principal.organization_id,
        )
        .with_for_update()
    )
    if consent is None:
        raise HTTPException(status_code=404, detail="Consent record not found")
    revoke_consent(consent, actor_id=principal.user.id, reason=payload.reason, session=session)
    storage = PrivateFileStorage(get_settings().private_storage_root)
    purge_session_audio_and_redact_transcripts(
        db, session, actor_id=principal.user.id, reason=payload.reason, storage=storage
    )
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


TRANSCRIPT_DISCLAIMER = (
    "Speech-to-text transcription only (openai/whisper-tiny). Uncertainty reflects acoustic "
    "recognition confidence, not candidate capability. Human review and approval are required."
)


def _segment_response(segment: InterviewTranscriptSegment) -> TranscriptSegmentResponse:
    revs = sorted(segment.revisions, key=lambda r: r.revision_number)
    current = revs[-1]
    is_redacted = (
        segment.redacted_at is not None
        or current.status == InterviewTranscriptStatus.redacted
    )
    return TranscriptSegmentResponse(
        id=segment.id,
        audio_asset_id=segment.audio_asset_id,
        segment_index=segment.segment_index,
        start_seconds=segment.start_seconds,
        end_seconds=segment.end_seconds,
        speaker_label=None if is_redacted else segment.speaker_label,
        uncertainty=segment.uncertainty,
        current_revision_number=segment.current_revision_number,
        current_revision=TranscriptRevisionResponse(
            id=current.id,
            revision_number=current.revision_number,
            text=REDACTED_PLACEHOLDER if is_redacted else current.text,
            status=current.status.value,
            change_note=current.change_note,
            edited_by=current.edited_by,
            created_at=current.created_at,
        ),
        redacted_at=segment.redacted_at,
        revisions=[
            TranscriptRevisionResponse(
                id=r.id,
                revision_number=r.revision_number,
                text=REDACTED_PLACEHOLDER if is_redacted else r.text,
                status=r.status.value,
                change_note=r.change_note,
                edited_by=r.edited_by,
                created_at=r.created_at,
            )
            for r in revs
        ],
        links=[TranscriptLinkResponse.model_validate(lk) for lk in segment.links],
    )


@router.post(
    "/{session_id}/audio",
    response_model=AudioAssetResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_interview_audio(
    session_id: str,
    principal: InterviewEditor,
    db: DbSession,
    file: Annotated[UploadFile, File(...)],
) -> AudioAssetResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    settings = get_settings()
    raw = await file.read()
    validated = validate_wav_upload(
        filename=file.filename,
        content_type=file.content_type,
        content=raw,
        max_size_bytes=settings.max_audio_size_bytes,
        max_duration_seconds=settings.max_audio_duration_seconds,
    )

    # Serialize the final consent check and asset commit with consent revocation.
    session = tenant_session_or_404(
        db, session_id, principal.organization_id, for_update=True
    )
    consent = active_consent_for_session(
        db, session_id=session.id, organization_id=principal.organization_id
    )
    if consent is None:
        raise HTTPException(
            status_code=409,
            detail="Active interview consent is required before uploading audio",
        )

    asset_id = new_id()
    key = audio_storage_key(principal.organization_id, session.id, asset_id)
    storage = PrivateFileStorage(settings.private_storage_root)
    storage.save(key, validated.content)

    asset = InterviewAudioAsset(
        id=asset_id,
        organization_id=principal.organization_id,
        session_id=session.id,
        consent_id=consent.id,
        original_filename=validated.filename,
        media_type=validated.media_type,
        size_bytes=len(validated.content),
        duration_seconds=validated.duration_seconds,
        sample_rate=validated.sample_rate,
        channels=validated.channels,
        content_hash=validated.content_hash,
        storage_key=key,
        status=InterviewAudioStatus.queued,
        attempt_count=0,
        max_attempts=settings.audio_max_attempts,
        model_name=settings.transcription_model,
        uploaded_by=principal.user.id,
    )
    db.add(asset)
    db.add(
        InterviewAudioEvent(
            organization_id=principal.organization_id,
            audio_asset_id=asset.id,
            status=InterviewAudioStatus.queued,
            attempt=0,
            message="Audio validated and queued for local Whisper Tiny transcription.",
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        storage.delete(key)
        raise HTTPException(
            status_code=409, detail="Duplicate audio file for this session"
        ) from exc

    enqueue_audio_transcription(asset.id, bind=db.get_bind())
    db.refresh(asset)
    return AudioAssetResponse.model_validate(asset)


@router.get("/{session_id}/audio", response_model=list[AudioAssetResponse])
def list_interview_audio(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> list[AudioAssetResponse]:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    return [AudioAssetResponse.model_validate(item) for item in session.audio_assets]


@router.get("/{session_id}/transcript", response_model=InterviewTranscriptResponse)
def get_interview_transcript(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> InterviewTranscriptResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    has_consent = (
        active_consent_for_session(
            db, session_id=session.id, organization_id=principal.organization_id
        )
        is not None
    )
    segments = sorted(session.transcript_segments, key=lambda s: (s.created_at, s.segment_index))
    return InterviewTranscriptResponse(
        session_id=session.id,
        disclaimer=TRANSCRIPT_DISCLAIMER,
        has_active_consent=has_consent,
        audio_assets=[AudioAssetResponse.model_validate(a) for a in session.audio_assets],
        segments=[_segment_response(seg) for seg in segments],
    )


@router.patch(
    "/{session_id}/transcript/segments/{segment_id}",
    response_model=TranscriptSegmentResponse,
)
def revise_transcript_segment(
    session_id: str,
    segment_id: str,
    payload: TranscriptSegmentRevisionCreate,
    principal: InterviewEditor,
    db: DbSession,
) -> TranscriptSegmentResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    segment = db.scalar(
        select(InterviewTranscriptSegment).where(
            InterviewTranscriptSegment.id == segment_id,
            InterviewTranscriptSegment.session_id == session.id,
            InterviewTranscriptSegment.organization_id == principal.organization_id,
        )
    )
    if segment is None:
        raise HTTPException(status_code=404, detail="Transcript segment not found")
    if segment.redacted_at is not None:
        raise HTTPException(status_code=409, detail="Redacted transcript segments cannot be edited")

    revs = sorted(segment.revisions, key=lambda r: r.revision_number)
    previous = revs[-1]
    next_rev = segment.current_revision_number + 1
    next_status = (
        InterviewTranscriptStatus(payload.status)
        if payload.status
        else (InterviewTranscriptStatus.proposed if payload.text else previous.status)
    )
    next_text = (
        REDACTED_PLACEHOLDER
        if next_status == InterviewTranscriptStatus.redacted
        else (payload.text or previous.text)
    )
    if next_status == InterviewTranscriptStatus.redacted:
        segment.original_text = REDACTED_PLACEHOLDER
        segment.speaker_label = None
        segment.redacted_at = datetime.now(UTC)
        for rev in revs:
            rev.text = REDACTED_PLACEHOLDER
            rev.status = InterviewTranscriptStatus.redacted
    elif payload.speaker_label is not None:
        segment.speaker_label = payload.speaker_label

    segment.current_revision_number = next_rev
    db.add(
        InterviewTranscriptRevision(
            organization_id=principal.organization_id,
            segment_id=segment.id,
            revision_number=next_rev,
            text=next_text,
            status=next_status,
            change_note=payload.change_note,
            edited_by=principal.user.id,
        )
    )
    db.commit()
    db.refresh(segment)
    return _segment_response(segment)


@router.post(
    "/{session_id}/transcript/links",
    response_model=TranscriptLinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def link_transcript_segment(
    session_id: str,
    payload: TranscriptLinkCreate,
    principal: InterviewEditor,
    db: DbSession,
) -> TranscriptLinkResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    segment = db.scalar(
        select(InterviewTranscriptSegment).where(
            InterviewTranscriptSegment.id == payload.segment_id,
            InterviewTranscriptSegment.session_id == session.id,
            InterviewTranscriptSegment.organization_id == principal.organization_id,
        )
    )
    if segment is None:
        raise HTTPException(status_code=404, detail="Transcript segment not found")
    if segment.redacted_at is not None:
        raise HTTPException(status_code=409, detail="Redacted segments cannot be linked")
    current_rev = sorted(segment.revisions, key=lambda r: r.revision_number)[-1]
    if current_rev.status != InterviewTranscriptStatus.approved:
        raise HTTPException(
            status_code=409, detail="Only approved transcript segments can be linked"
        )

    criterion = db.scalar(
        select(EvaluationCriterion).where(
            EvaluationCriterion.id == payload.criterion_id,
            EvaluationCriterion.configuration_id == session.configuration_id,
            EvaluationCriterion.organization_id == principal.organization_id,
        )
    )
    if criterion is None:
        raise HTTPException(status_code=404, detail="Criterion not found for this interview")

    if payload.question_id is not None:
        question = db.scalar(
            select(InterviewQuestion).where(
                InterviewQuestion.id == payload.question_id,
                InterviewQuestion.session_id == session.id,
                InterviewQuestion.organization_id == principal.organization_id,
            )
        )
        if question is None:
            raise HTTPException(status_code=404, detail="Interview question not found")

    link = InterviewTranscriptLink(
        organization_id=principal.organization_id,
        session_id=session.id,
        segment_id=segment.id,
        question_id=payload.question_id,
        criterion_id=criterion.id,
        linked_by=principal.user.id,
        note=payload.note,
    )
    db.add(link)
    db.commit()
    db.refresh(link)
    return TranscriptLinkResponse.model_validate(link)


@router.delete(
    "/{session_id}/transcript/links/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def unlink_transcript_segment(
    session_id: str,
    link_id: str,
    principal: InterviewEditor,
    db: DbSession,
) -> None:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    link = db.scalar(
        select(InterviewTranscriptLink).where(
            InterviewTranscriptLink.id == link_id,
            InterviewTranscriptLink.session_id == session.id,
            InterviewTranscriptLink.organization_id == principal.organization_id,
        )
    )
    if link is None:
        raise HTTPException(status_code=404, detail="Transcript link not found")
    db.delete(link)
    db.commit()


@router.post(
    "/{session_id}/answer-evidence/analyze",
    response_model=AnswerEvidenceRunResponse,
    status_code=status.HTTP_201_CREATED,
)
def analyze_session_answer_evidence(
    session_id: str,
    principal: InterviewEditor,
    db: DbSession,
    payload: AnswerEvidenceAnalyzeRequest | None = None,
) -> AnswerEvidenceRunResponse:
    payload = payload or AnswerEvidenceAnalyzeRequest()
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    run = analyze_answer_evidence(
        db,
        session=session,
        actor_id=principal.user.id,
        requested_provider=payload.provider,
        fallback_to_deterministic=payload.fallback_to_deterministic,
    )
    return AnswerEvidenceRunResponse.model_validate(run)


@router.get(
    "/{session_id}/answer-evidence",
    response_model=InterviewAnswerEvidenceResponse,
)
def get_session_answer_evidence(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> InterviewAnswerEvidenceResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    return build_answer_evidence_response(db, session)


@router.post(
    "/{session_id}/answer-evidence/findings/{finding_id}/reviews",
    response_model=AnswerFindingReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_answer_finding_review(
    session_id: str,
    finding_id: str,
    payload: AnswerFindingReviewCreate,
    principal: CurrentPrincipal,
    db: DbSession,
) -> AnswerFindingReviewResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    rev = review_answer_finding(
        db,
        session=session,
        finding_id=finding_id,
        reviewer_id=principal.user.id,
        decision=AnswerReviewDecision(payload.decision),
        corrected_state=(
            AnswerFindingState(payload.corrected_state) if payload.corrected_state else None
        ),
        corrected_summary=payload.corrected_summary,
        comment=payload.comment,
    )
    return AnswerFindingReviewResponse.model_validate(rev)


@router.post(
    "/{session_id}/summary/generate",
    response_model=InterviewSummaryWrapperResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_session_summary(
    session_id: str,
    principal: InterviewEditor,
    db: DbSession,
    payload: InterviewSummaryGenerateRequest | None = None,
) -> InterviewSummaryWrapperResponse:
    payload = payload or InterviewSummaryGenerateRequest()
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    generate_interview_summary(
        db,
        session=session,
        actor_id=principal.user.id,
        requested_provider=payload.provider,
        fallback_to_deterministic=payload.fallback_to_deterministic,
    )
    db.refresh(session)
    return build_summary_wrapper_response(db, session)


@router.get("/{session_id}/summary", response_model=InterviewSummaryWrapperResponse)
def get_session_summary(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> InterviewSummaryWrapperResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    return build_summary_wrapper_response(db, session)


@router.patch("/{session_id}/summary", response_model=InterviewSummaryWrapperResponse)
def patch_session_summary(
    session_id: str,
    payload: InterviewSummaryRevisionCreate,
    principal: InterviewEditor,
    db: DbSession,
) -> InterviewSummaryWrapperResponse:
    session = tenant_session_or_404(db, session_id, principal.organization_id)
    revise_interview_summary(
        db,
        session=session,
        actor_id=principal.user.id,
        summary_text=payload.summary_text,
        status=payload.status,
        change_note=payload.change_note,
    )
    db.refresh(session)
    return build_summary_wrapper_response(db, session)
