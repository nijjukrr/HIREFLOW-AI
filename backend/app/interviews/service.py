import hashlib
import json
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.routes.candidates import tenant_candidate_or_404
from backend.app.db.models import (
    AssessmentReview,
    CandidateEvaluation,
    CriterionAssessment,
    CriterionCategory,
    EvaluationCriterion,
    EvidenceSpan,
    EvidenceState,
    InterviewAssessmentRun,
    InterviewConsent,
    InterviewQuestion,
    InterviewQuestionRevision,
    InterviewQuestionStatus,
    InterviewSession,
    InterviewSessionInterviewer,
    InterviewStatus,
    Membership,
    ResumeStatus,
    ResumeVersion,
    User,
)
from backend.app.evaluations.criteria import latest_configuration, tenant_job_or_404
from backend.app.evaluations.retrieval import contains_term
from backend.app.schemas.interviews import (
    AssessmentRunResponse,
    ConsentResponse,
    InterviewDetailResponse,
    InterviewerResponse,
    InterviewQuestionResponse,
    InterviewSummaryResponse,
    QuestionRevisionResponse,
)

PREPARATION_ENGINE_VERSION = "interview-preparation-v1"


def tenant_session_or_404(db: Session, session_id: str, organization_id: str) -> InterviewSession:
    session = db.scalar(
        select(InterviewSession).where(
            InterviewSession.id == session_id,
            InterviewSession.organization_id == organization_id,
        )
    )
    if session is None:
        raise HTTPException(status_code=404, detail="Interview session not found")
    return session


def valid_interviewer(db: Session, *, user_id: str, organization_id: str) -> User:
    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == user_id,
            Membership.organization_id == organization_id,
        )
    )
    if membership is None or not membership.user.is_active:
        raise HTTPException(
            status_code=422, detail="Interviewer is not an active organization member"
        )
    return membership.user


def latest_completed_resume(
    db: Session, *, candidate_id: str, organization_id: str
) -> ResumeVersion:
    version = db.scalar(
        select(ResumeVersion)
        .where(
            ResumeVersion.candidate_id == candidate_id,
            ResumeVersion.organization_id == organization_id,
            ResumeVersion.status == ResumeStatus.completed,
        )
        .order_by(ResumeVersion.version_number.desc())
    )
    if version is None:
        raise HTTPException(status_code=409, detail="Candidate has no completed resume version")
    return version


def active_consent(session: InterviewSession) -> bool:
    return any(item.revoked_at is None for item in session.consents)


def current_revision(question: InterviewQuestion) -> InterviewQuestionRevision:
    return next(
        revision
        for revision in reversed(question.revisions)
        if revision.revision_number == question.current_revision_number
    )


def question_response(question: InterviewQuestion) -> InterviewQuestionResponse:
    revisions = [QuestionRevisionResponse.model_validate(item) for item in question.revisions]
    return InterviewQuestionResponse(
        id=question.id,
        criterion_id=question.criterion_id,
        criterion_name=question.criterion.name,
        position=question.position,
        question_type=question.question_type,
        original_text=question.original_text,
        rationale=question.rationale,
        source_gap_state=question.source_gap_state,
        supporting_evidence_ids=list(question.supporting_evidence_ids),
        current_revision_number=question.current_revision_number,
        current_revision=QuestionRevisionResponse.model_validate(current_revision(question)),
        revisions=revisions,
    )


def summary_response(session: InterviewSession) -> InterviewSummaryResponse:
    approved = sum(
        current_revision(question).status == InterviewQuestionStatus.approved
        for question in session.questions
    )
    return InterviewSummaryResponse(
        id=session.id,
        candidate_id=session.candidate_id,
        candidate_name=session.candidate.display_name,
        job_id=session.job_id,
        job_title=session.job.title,
        configuration_id=session.configuration_id,
        configuration_version=session.configuration.version,
        resume_version_id=session.resume_version_id,
        resume_version_number=session.resume_version.version_number,
        stage=session.stage,
        status=session.status,
        scheduled_at=session.scheduled_at,
        timezone=session.timezone,
        duration_minutes=session.duration_minutes,
        notes=session.notes,
        active_consent=active_consent(session),
        question_count=len(session.questions),
        approved_question_count=approved,
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def detail_response(session: InterviewSession) -> InterviewDetailResponse:
    base = summary_response(session).model_dump()
    return InterviewDetailResponse(
        **base,
        interviewers=[
            InterviewerResponse(
                id=item.id,
                user_id=item.user_id,
                full_name=item.user.full_name,
                assignment_role=item.assignment_role,
                created_at=item.created_at,
            )
            for item in session.interviewers
        ],
        consents=[ConsentResponse.model_validate(item) for item in session.consents],
        assessment_runs=[
            AssessmentRunResponse(
                id=item.id,
                configuration_id=item.configuration_id,
                resume_version_id=item.resume_version_id,
                evaluation_id=item.evaluation_id,
                engine_version=item.engine_version,
                input_checksum=item.input_checksum,
                created_at=item.created_at,
            )
            for item in session.assessment_runs
        ],
        questions=[
            question_response(item) for item in sorted(session.questions, key=lambda q: q.position)
        ],
    )


def create_session(
    db: Session,
    *,
    organization_id: str,
    actor_id: str,
    candidate_id: str,
    job_id: str,
    stage: str,
    scheduled_at: datetime | None,
    timezone: str,
    duration_minutes: int | None,
    notes: str | None,
    interviewer_ids: list[str],
) -> InterviewSession:
    candidate = tenant_candidate_or_404(candidate_id, organization_id, db)
    job = tenant_job_or_404(db, job_id, organization_id)
    configuration = latest_configuration(db, job.id, organization_id)
    if configuration is None or not configuration.criteria:
        raise HTTPException(
            status_code=409, detail="Job requires at least one evaluation criterion"
        )
    resume = latest_completed_resume(db, candidate_id=candidate.id, organization_id=organization_id)
    resolved_interviewers = interviewer_ids or [actor_id]
    for user_id in resolved_interviewers:
        valid_interviewer(db, user_id=user_id, organization_id=organization_id)
    session = InterviewSession(
        organization_id=organization_id,
        candidate_id=candidate.id,
        job_id=job.id,
        configuration_id=configuration.id,
        resume_version_id=resume.id,
        stage=stage.strip(),
        scheduled_at=scheduled_at,
        timezone=timezone.strip(),
        duration_minutes=duration_minutes,
        notes=notes,
        created_by=actor_id,
    )
    for user_id in resolved_interviewers:
        session.interviewers.append(
            InterviewSessionInterviewer(
                organization_id=organization_id,
                user_id=user_id,
                assigned_by=actor_id,
                assignment_role="lead" if user_id == actor_id else "interviewer",
            )
        )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def _effective_state(assessment: CriterionAssessment) -> EvidenceState:
    state = assessment.original_state
    reviews = sorted(assessment.reviews, key=lambda item: item.created_at)
    for review in reviews:
        if isinstance(review, AssessmentReview) and review.corrected_state is not None:
            state = review.corrected_state
    return state


def _criterion_sources(
    db: Session,
    *,
    session: InterviewSession,
    criterion: EvaluationCriterion,
    evaluation: CandidateEvaluation | None,
) -> tuple[EvidenceState, list[str], str | None]:
    if evaluation is not None:
        assessment = next(
            (item for item in evaluation.assessments if item.criterion_id == criterion.id), None
        )
        if assessment is not None:
            ids = [item.evidence_span_id for item in assessment.evidence]
            snippet = assessment.evidence[0].snippet if assessment.evidence else None
            return _effective_state(assessment), ids, snippet
    spans = list(
        db.scalars(
            select(EvidenceSpan).where(
                EvidenceSpan.organization_id == session.organization_id,
                EvidenceSpan.resume_version_id == session.resume_version_id,
            )
        )
    )
    matched = [
        span for span in spans if any(contains_term(span.snippet, term) for term in criterion.terms)
    ]
    terms = {
        term.casefold()
        for span in matched
        for term in criterion.terms
        if contains_term(span.snippet, term)
    }
    expected = {term.casefold() for term in criterion.terms}
    state = (
        EvidenceState.demonstrated
        if expected and expected.issubset(terms)
        else EvidenceState.partially_demonstrated
        if matched
        else EvidenceState.not_evidenced
    )
    return state, [span.id for span in matched[:5]], matched[0].snippet if matched else None


def _question_type(criterion: EvaluationCriterion, state: EvidenceState) -> str:
    if state in {EvidenceState.not_evidenced, EvidenceState.partially_demonstrated}:
        return "clarification"
    if state == EvidenceState.requires_human_verification:
        return "evidence_verification"
    if criterion.category == CriterionCategory.experience:
        return "experience_based"
    if criterion.category == CriterionCategory.project:
        return "project_based"
    return "technical"


def _question_text(
    criterion: EvaluationCriterion, state: EvidenceState, snippet: str | None
) -> tuple[str, str]:
    if state == EvidenceState.not_evidenced:
        return (
            f"Please describe any experience you have with {criterion.name}, if applicable. "
            "This requirement was not evidenced in the submitted resume.",
            (
                "Clarifies a job requirement without treating missing resume evidence as proof "
                "of absence."
            ),
        )
    if state == EvidenceState.requires_human_verification:
        return (
            f"The available evidence for {criterion.name} is uncertain. Please clarify your "
            "personal contribution and provide a specific example.",
            "Routes uncertain or conflicting evidence to human verification.",
        )
    safe_snippet = " ".join((snippet or "").split())[:180]
    if safe_snippet:
        return (
            f"Your resume includes evidence related to {criterion.name}: “{safe_snippet}”. "
            "Please explain what you personally did, the decisions you made, and the outcome.",
            "Deepens an explicit resume claim while preserving its source evidence.",
        )
    return (
        f"Please walk us through a specific example that demonstrates {criterion.name}.",
        "Requests job-relevant evidence for the configured criterion.",
    )


def generate_questions(
    db: Session, *, session: InterviewSession, actor_id: str
) -> InterviewAssessmentRun:
    evaluation = db.scalar(
        select(CandidateEvaluation).where(
            CandidateEvaluation.organization_id == session.organization_id,
            CandidateEvaluation.candidate_id == session.candidate_id,
            CandidateEvaluation.job_id == session.job_id,
            CandidateEvaluation.configuration_id == session.configuration_id,
            CandidateEvaluation.resume_version_id == session.resume_version_id,
        )
    )
    prepared: list[tuple[EvaluationCriterion, EvidenceState, list[str], str | None]] = []
    for criterion in session.configuration.criteria:
        state, evidence_ids, snippet = _criterion_sources(
            db, session=session, criterion=criterion, evaluation=evaluation
        )
        prepared.append((criterion, state, evidence_ids, snippet))
    checksum_payload = {
        "session_id": session.id,
        "configuration_id": session.configuration_id,
        "resume_version_id": session.resume_version_id,
        "evaluation_id": evaluation.id if evaluation else None,
        "criteria": [
            {
                "id": criterion.id,
                "name": criterion.name,
                "description": criterion.description,
                "terms": criterion.terms,
                "related_terms": criterion.related_terms,
                "state": state.value,
                "evidence_ids": evidence_ids,
            }
            for criterion, state, evidence_ids, _ in prepared
        ],
    }
    checksum = hashlib.sha256(
        json.dumps(checksum_payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    existing = db.scalar(
        select(InterviewAssessmentRun).where(
            InterviewAssessmentRun.session_id == session.id,
            InterviewAssessmentRun.input_checksum == checksum,
            InterviewAssessmentRun.engine_version == PREPARATION_ENGINE_VERSION,
        )
    )
    if existing is not None:
        return existing
    run = InterviewAssessmentRun(
        organization_id=session.organization_id,
        session_id=session.id,
        configuration_id=session.configuration_id,
        resume_version_id=session.resume_version_id,
        evaluation_id=evaluation.id if evaluation else None,
        engine_version=PREPARATION_ENGINE_VERSION,
        input_checksum=checksum,
        created_by=actor_id,
    )
    db.add(run)
    db.flush()
    for position, (criterion, state, evidence_ids, snippet) in enumerate(prepared, 1):
        text, rationale = _question_text(criterion, state, snippet)
        question = InterviewQuestion(
            organization_id=session.organization_id,
            session_id=session.id,
            assessment_run_id=run.id,
            criterion_id=criterion.id,
            position=position,
            question_type=_question_type(criterion, state),
            original_text=text,
            rationale=rationale,
            source_gap_state=state,
            supporting_evidence_ids=evidence_ids,
        )
        question.revisions.append(
            InterviewQuestionRevision(
                organization_id=session.organization_id,
                revision_number=1,
                question_text=text,
                status=InterviewQuestionStatus.proposed,
                change_note="Deterministic question generation",
                edited_by=actor_id,
            )
        )
        db.add(question)
    session.status = InterviewStatus.prepared
    db.commit()
    db.refresh(run)
    return run


def ensure_ready(session: InterviewSession) -> None:
    if not active_consent(session):
        raise HTTPException(status_code=409, detail="Active candidate consent is required")
    if not session.questions or any(
        current_revision(item).status != InterviewQuestionStatus.approved
        for item in session.questions
    ):
        raise HTTPException(status_code=409, detail="All interview questions must be approved")


def revoke_consent(
    consent: InterviewConsent, *, actor_id: str, reason: str, session: InterviewSession
) -> None:
    if consent.revoked_at is not None:
        raise HTTPException(status_code=409, detail="Consent is already revoked")
    consent.revoked_at = datetime.now(UTC)
    consent.revoked_by = actor_id
    consent.revocation_reason = reason
    if session.status == InterviewStatus.ready:
        session.status = InterviewStatus.prepared
