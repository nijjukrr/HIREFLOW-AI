from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.models import (
    ConsentDecision,
    InterviewConsent,
    InterviewInvitation,
    InterviewLiveRun,
    InterviewQuestionProgress,
    InterviewQuestionStatus,
    InterviewStatus,
    InvitationStatus,
    LiveInterviewStatus,
    LiveQuestionState,
)
from backend.app.interviews.service import current_revision
from backend.app.invitations.service import record_event


def active_candidate_consent(
    db: Session, invitation: InterviewInvitation
) -> InterviewConsent | None:
    return db.scalar(
        select(InterviewConsent).where(
            InterviewConsent.invitation_id == invitation.id,
            InterviewConsent.decision == ConsentDecision.accepted,
            InterviewConsent.revoked_at.is_(None),
        )
    )


def live_run_for_invitation(
    db: Session, invitation: InterviewInvitation, *, for_update: bool = False
) -> InterviewLiveRun | None:
    statement = select(InterviewLiveRun).where(
        InterviewLiveRun.invitation_id == invitation.id,
        InterviewLiveRun.organization_id == invitation.organization_id,
        InterviewLiveRun.session_id == invitation.session_id,
    )
    if for_update:
        statement = statement.with_for_update()
    return db.scalar(statement)


def start_live_interview(
    db: Session, invitation: InterviewInvitation, *, request_id: str | None
) -> InterviewLiveRun:
    if invitation.status != InvitationStatus.accepted:
        raise HTTPException(status_code=409, detail="Accept the invitation before starting")
    if active_candidate_consent(db, invitation) is None:
        raise HTTPException(status_code=409, detail="Active candidate consent is required")
    existing = live_run_for_invitation(db, invitation, for_update=True)
    if existing is not None:
        return existing
    session = invitation.session
    if session.status != InterviewStatus.ready:
        raise HTTPException(
            status_code=409, detail="The recruiter has not marked this interview ready"
        )
    ordered = sorted(session.questions, key=lambda item: (item.position, item.id))
    approved = [
        (question, current_revision(question))
        for question in ordered
        if current_revision(question).status == InterviewQuestionStatus.approved
    ]
    if not approved or len(approved) != len(ordered):
        raise HTTPException(status_code=409, detail="All interview questions must be approved")
    now = datetime.now(UTC)
    run = InterviewLiveRun(
        organization_id=invitation.organization_id,
        session_id=session.id,
        invitation_id=invitation.id,
        status=LiveInterviewStatus.in_progress,
        current_position=1,
        approved_question_count=len(approved),
        interview_type=session.interview_type,
        difficulty=session.difficulty,
        competency_ids=list(session.competency_ids),
        max_follow_up_questions=session.max_follow_up_questions,
        started_at=now,
    )
    db.add(run)
    db.flush()
    for position, (question, revision) in enumerate(approved, 1):
        db.add(
            InterviewQuestionProgress(
                organization_id=invitation.organization_id,
                live_run_id=run.id,
                question_id=question.id,
                question_revision_id=revision.id,
                position=position,
                question_text=revision.question_text,
                state=LiveQuestionState.active if position == 1 else LiveQuestionState.pending,
                activated_at=now if position == 1 else None,
            )
        )
    record_event(
        db,
        invitation,
        "live_interview_started",
        actor_source="candidate",
        actor_id=None,
        request_id=request_id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        concurrent = live_run_for_invitation(db, invitation)
        if concurrent is None:
            raise
        return concurrent
    db.refresh(run)
    return run


def advance_after_question(
    run: InterviewLiveRun, question: InterviewQuestionProgress, *, now: datetime
) -> None:
    pending = next(
        (
            item
            for item in run.questions
            if item.position > question.position and item.state == LiveQuestionState.pending
        ),
        None,
    )
    run.version += 1
    if pending is None:
        run.status = LiveInterviewStatus.completed
        run.completed_at = now
        run.current_position = run.approved_question_count
        run.session.status = InterviewStatus.completed
    else:
        pending.state = LiveQuestionState.active
        pending.activated_at = now
        run.current_position = pending.position
        run.status = LiveInterviewStatus.in_progress


def transition_question(
    db: Session,
    invitation: InterviewInvitation,
    *,
    progress_id: str,
    action: str,
    reason: str | None,
    request_id: str | None,
) -> InterviewLiveRun:
    if active_candidate_consent(db, invitation) is None:
        raise HTTPException(status_code=409, detail="Active candidate consent is required")
    run = live_run_for_invitation(db, invitation, for_update=True)
    if run is None:
        raise HTTPException(status_code=409, detail="Start the interview before changing progress")
    if run.status == LiveInterviewStatus.completed:
        raise HTTPException(status_code=409, detail="The interview is already completed")
    question = db.scalar(
        select(InterviewQuestionProgress)
        .where(
            InterviewQuestionProgress.id == progress_id,
            InterviewQuestionProgress.live_run_id == run.id,
            InterviewQuestionProgress.organization_id == invitation.organization_id,
        )
        .with_for_update()
    )
    if question is None:
        raise HTTPException(status_code=404, detail="Active interview question not found")
    now = datetime.now(UTC)
    if action == "recovery":
        if question.state != LiveQuestionState.active:
            raise HTTPException(
                status_code=409, detail="Only the active question can require recovery"
            )
        question.state = LiveQuestionState.recovery_required
        question.recovery_reason = reason or "Candidate reported a recoverable recording failure"
        run.status = LiveInterviewStatus.recovery_required
    elif action == "retry":
        if question.state != LiveQuestionState.recovery_required:
            raise HTTPException(status_code=409, detail="Only a recovery question can be retried")
        question.state = LiveQuestionState.active
        question.recovery_reason = None
        question.attempt_count += 1
        run.status = LiveInterviewStatus.in_progress
    elif action == "skip":
        if question.state not in {LiveQuestionState.active, LiveQuestionState.recovery_required}:
            raise HTTPException(status_code=409, detail="Only the current question can be skipped")
        question.state = LiveQuestionState.skipped
        question.skipped_at = now
        advance_after_question(run, question, now=now)
    else:
        raise HTTPException(status_code=422, detail="Unsupported interview transition")
    record_event(
        db,
        invitation,
        f"live_question_{action}",
        actor_source="candidate",
        actor_id=None,
        request_id=request_id,
    )
    db.commit()
    db.refresh(run)
    return run
