from datetime import UTC, datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.core.config import get_settings
from backend.app.db.models import (
    ConsentDecision,
    ConsentSource,
    InterviewConsent,
    InterviewInvitation,
    InterviewQuestionProgress,
    InvitationStatus,
    LiveInterviewStatus,
    LiveQuestionState,
    Role,
)
from backend.app.interviews.audio import validate_wav_upload
from backend.app.interviews.audio_ingestion import persist_audio_upload
from backend.app.interviews.live import (
    active_candidate_consent,
    advance_after_question,
    live_run_for_invitation,
    start_live_interview,
    transition_question,
)
from backend.app.interviews.service import revoke_consent, tenant_session_or_404
from backend.app.interviews.transcription import purge_session_audio_and_redact_transcripts
from backend.app.invitations.rate_limit import CandidateExchangeRateLimiter
from backend.app.invitations.service import (
    CANDIDATE_COOKIE,
    CandidatePrincipal,
    candidate_principal,
    create_invitation,
    invitation_response,
    mask_email,
    organization_name,
    record_event,
    redeem_invitation,
    revoke_access_sessions,
    verify_csrf,
)
from backend.app.resumes.storage import PrivateFileStorage
from backend.app.schemas.interviews import AudioAssetResponse
from backend.app.schemas.invitations import (
    CandidateConsentResponse,
    CandidateConsentRevoke,
    CandidateDecision,
    CandidateExchangeResponse,
    CandidateInterviewResponse,
    ConsentNoticeResponse,
    InvitationCreate,
    InvitationResponse,
    InvitationRevoke,
    LiveInterviewResponse,
    LiveQuestionResponse,
    LiveQuestionTransition,
    TokenExchange,
)

recruiter_router = APIRouter(prefix="/interviews", tags=["candidate invitations"])
candidate_router = APIRouter(prefix="/candidate-access", tags=["candidate access"])
InvitationEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]
_rate_settings = get_settings()
_exchange_limiter = CandidateExchangeRateLimiter(
    limit=_rate_settings.candidate_exchange_rate_limit,
    window_seconds=_rate_settings.candidate_exchange_rate_window_seconds,
    redis_url=_rate_settings.redis_url,
)


def _verify_origin(request: Request) -> None:
    settings = get_settings()
    origin = request.headers.get("origin")
    allowed = {item.rstrip("/") for item in settings.cors_origins}
    allowed.add(settings.frontend_base_url.rstrip("/"))
    if origin and origin.rstrip("/") not in allowed:
        raise HTTPException(status_code=403, detail="Invalid request origin")
    if not origin and settings.app_env.casefold() == "production":
        raise HTTPException(status_code=403, detail="Request origin is required")


def _limit_exchange(request: Request) -> None:
    key = request.client.host if request.client else "unknown"
    if not _exchange_limiter.allow(key):
        raise HTTPException(status_code=429, detail="Try again later")


def _tenant_invitation_or_404(
    db: DbSession,
    invitation_id: str,
    session_id: str,
    organization_id: str,
    *,
    for_update: bool = False,
) -> InterviewInvitation:
    statement = select(InterviewInvitation).where(
        InterviewInvitation.id == invitation_id,
        InterviewInvitation.session_id == session_id,
        InterviewInvitation.organization_id == organization_id,
    )
    if for_update:
        statement = statement.with_for_update()
    invitation = db.scalar(statement)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found")
    return invitation


@recruiter_router.post(
    "/{session_id}/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_candidate_invitation(
    session_id: str,
    payload: InvitationCreate,
    request: Request,
    principal: InvitationEditor,
    db: DbSession,
) -> InvitationResponse:
    interview = tenant_session_or_404(db, session_id, principal.organization_id)
    invitation, raw_token = create_invitation(
        db,
        session=interview,
        actor_id=principal.user.id,
        delivery_email=str(payload.delivery_email),
        expires_in_hours=payload.expires_in_hours,
        notice_version=payload.consent_notice_version,
        request_id=request.state.request_id,
    )
    resp_data = invitation_response(invitation, raw_token=raw_token)
    if get_settings().smtp_enabled and invitation.notifications and resp_data.get("invitation_url"):
        from backend.app.tasks import dispatch_invitation_notification_task

        dispatch_invitation_notification_task.delay(
            invitation.notifications[-1].id,
            principal.organization_id,
            str(resp_data["invitation_url"]),
        )
    return InvitationResponse(**resp_data)


@recruiter_router.get("/{session_id}/invitations", response_model=list[InvitationResponse])
def list_candidate_invitations(
    session_id: str, principal: CurrentPrincipal, db: DbSession
) -> list[InvitationResponse]:
    tenant_session_or_404(db, session_id, principal.organization_id)
    invitations = db.scalars(
        select(InterviewInvitation)
        .where(
            InterviewInvitation.session_id == session_id,
            InterviewInvitation.organization_id == principal.organization_id,
        )
        .options(
            joinedload(InterviewInvitation.consent_notice),
            selectinload(InterviewInvitation.notifications),
        )
        .order_by(InterviewInvitation.created_at.desc())
    ).all()
    return [InvitationResponse(**invitation_response(item)) for item in invitations]


@recruiter_router.post(
    "/{session_id}/invitations/{invitation_id}/revoke",
    response_model=InvitationResponse,
)
def revoke_candidate_invitation(
    session_id: str,
    invitation_id: str,
    payload: InvitationRevoke,
    request: Request,
    principal: InvitationEditor,
    db: DbSession,
) -> InvitationResponse:
    tenant_session_or_404(db, session_id, principal.organization_id, for_update=True)
    invitation = _tenant_invitation_or_404(
        db,
        invitation_id,
        session_id,
        principal.organization_id,
        for_update=True,
    )
    if invitation.status in {InvitationStatus.revoked, InvitationStatus.expired}:
        raise HTTPException(status_code=409, detail="Invitation is already unavailable")
    now = datetime.now(UTC)
    invitation.status = InvitationStatus.revoked
    invitation.revoked_at = now
    invitation.revoked_by = principal.user.id
    invitation.revocation_reason = payload.reason
    revoke_access_sessions(invitation, now)
    record_event(
        db,
        invitation,
        "invitation_revoked",
        actor_source="recruiter",
        actor_id=principal.user.id,
        request_id=request.state.request_id,
    )
    db.commit()
    db.refresh(invitation)
    return InvitationResponse(**invitation_response(invitation))


@recruiter_router.post(
    "/{session_id}/invitations/{invitation_id}/reissue",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def reissue_candidate_invitation(
    session_id: str,
    invitation_id: str,
    request: Request,
    principal: InvitationEditor,
    db: DbSession,
) -> InvitationResponse:
    tenant_session_or_404(db, session_id, principal.organization_id, for_update=True)
    invitation = _tenant_invitation_or_404(
        db,
        invitation_id,
        session_id,
        principal.organization_id,
        for_update=True,
    )
    now = datetime.now(UTC)
    invitation.status = InvitationStatus.revoked
    invitation.revoked_at = now
    invitation.revoked_by = principal.user.id
    invitation.revocation_reason = "Reissued by recruiter"
    revoke_access_sessions(invitation, now)
    record_event(
        db,
        invitation,
        "invitation_reissued",
        actor_source="recruiter",
        actor_id=principal.user.id,
        request_id=request.state.request_id,
    )
    replacement, raw_token = create_invitation(
        db,
        session=invitation.session,
        actor_id=principal.user.id,
        delivery_email=invitation.destination_email_normalized,
        expires_in_hours=72,
        notice_version=invitation.consent_notice.version,
        request_id=request.state.request_id,
    )
    return InvitationResponse(**invitation_response(replacement, raw_token=raw_token))


def _candidate_dependency(
    db: DbSession,
    candidate_session: Annotated[str | None, Cookie(alias=CANDIDATE_COOKIE)] = None,
) -> CandidatePrincipal:
    return candidate_principal(db, candidate_session)


CandidateAccess = Annotated[CandidatePrincipal, Depends(_candidate_dependency)]


def _require_csrf(
    request: Request,
    principal: CandidateAccess,
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> CandidatePrincipal:
    _verify_origin(request)
    verify_csrf(principal, csrf_token)
    return principal


CandidateMutation = Annotated[CandidatePrincipal, Depends(_require_csrf)]


def _live_response(run) -> LiveInterviewResponse:
    ordered = sorted(run.questions, key=lambda item: item.position)
    visible = []
    current = None
    for item in ordered:
        is_current = item.state in {
            LiveQuestionState.active,
            LiveQuestionState.recovery_required,
        }
        response = LiveQuestionResponse(
            id=item.id,
            position=item.position,
            question_text=None if item.state == LiveQuestionState.pending else item.question_text,
            state=item.state.value,
            attempt_count=item.attempt_count,
            has_recording=item.audio_asset_id is not None,
            recovery_reason=item.recovery_reason,
        )
        visible.append(response)
        if is_current:
            current = response
    return LiveInterviewResponse(
        id=run.id,
        status=run.status.value,
        current_position=run.current_position,
        approved_question_count=run.approved_question_count,
        interview_type=run.interview_type,
        difficulty=run.difficulty,
        max_follow_up_questions=run.max_follow_up_questions,
        started_at=run.started_at,
        completed_at=run.completed_at,
        version=run.version,
        questions=visible,
        current_question=current,
    )


@candidate_router.post("/exchange", response_model=CandidateExchangeResponse)
def exchange_invitation(
    payload: TokenExchange, response: Response, request: Request, db: DbSession
) -> CandidateExchangeResponse:
    _verify_origin(request)
    _limit_exchange(request)
    access, session_token, csrf_token = redeem_invitation(
        db, payload.token, request_id=request.state.request_id
    )
    secure = get_settings().app_env.casefold() == "production"
    response.set_cookie(
        CANDIDATE_COOKIE,
        session_token,
        httponly=True,
        secure=secure,
        samesite="strict",
        max_age=get_settings().candidate_session_expire_minutes * 60,
        path="/api/v1/candidate-access",
    )
    return CandidateExchangeResponse(csrf_token=csrf_token, expires_at=access.expires_at)


def _consent_status(invitation: InterviewInvitation) -> str:
    rows = [item for item in invitation.session.consents if item.invitation_id == invitation.id]
    if not rows:
        return "not_recorded"
    latest = max(rows, key=lambda item: item.consented_at)
    return latest.decision.value


@candidate_router.get("/interview", response_model=CandidateInterviewResponse)
def candidate_interview(principal: CandidateAccess, db: DbSession) -> CandidateInterviewResponse:
    invitation = principal.invitation
    interview = invitation.session
    return CandidateInterviewResponse(
        organization_name=organization_name(db, invitation),
        candidate_display_name=invitation.candidate.display_name,
        destination_email_masked=mask_email(invitation.destination_email_normalized),
        job_title=interview.job.title,
        stage=interview.stage,
        interview_type=interview.interview_type,
        scheduled_at=interview.scheduled_at,
        timezone=interview.timezone,
        duration_minutes=interview.duration_minutes,
        invitation_status=invitation.status.value,
        consent_status=_consent_status(invitation),
    )


@candidate_router.post("/invitation-decision", response_model=CandidateInterviewResponse)
def candidate_invitation_decision(
    payload: CandidateDecision,
    request: Request,
    principal: CandidateMutation,
    db: DbSession,
) -> CandidateInterviewResponse:
    invitation = principal.invitation
    desired = InvitationStatus(payload.decision)
    if invitation.status == desired:
        return candidate_interview(principal, db)
    if invitation.status != InvitationStatus.redeemed:
        raise HTTPException(status_code=409, detail="Invitation decision cannot be changed")
    now = datetime.now(UTC)
    invitation.status = desired
    if desired == InvitationStatus.accepted:
        invitation.invitation_accepted_at = now
    else:
        invitation.invitation_declined_at = now
    record_event(
        db,
        invitation,
        f"invitation_{payload.decision}",
        actor_source="candidate",
        actor_id=None,
        request_id=request.state.request_id,
    )
    db.commit()
    return candidate_interview(principal, db)


@candidate_router.get("/consent-notice", response_model=ConsentNoticeResponse)
def candidate_consent_notice(principal: CandidateAccess) -> ConsentNoticeResponse:
    notice = principal.invitation.consent_notice
    return ConsentNoticeResponse(
        version=notice.version,
        title=notice.title,
        body=notice.body,
        purposes=list(notice.purposes),
        content_checksum=notice.content_checksum,
    )


@candidate_router.post("/consent-decision", response_model=CandidateConsentResponse)
def candidate_consent_decision(
    payload: CandidateDecision,
    request: Request,
    principal: CandidateMutation,
    db: DbSession,
) -> CandidateConsentResponse:
    invitation = principal.invitation
    if invitation.status != InvitationStatus.accepted:
        raise HTTPException(status_code=409, detail="Accept the invitation before deciding consent")
    session = tenant_session_or_404(
        db,
        invitation.session_id,
        invitation.organization_id,
        for_update=True,
    )
    existing = [item for item in invitation.session.consents if item.invitation_id == invitation.id]
    if existing:
        latest = max(existing, key=lambda item: item.consented_at)
        if latest.decision.value == payload.decision:
            return CandidateConsentResponse(
                decision=latest.decision.value,
                notice_version=invitation.consent_notice.version,
                candidate_attested_at=latest.candidate_attested_at,
                revoked_at=latest.revoked_at,
            )
        raise HTTPException(status_code=409, detail="Consent decision is already recorded")
    now = datetime.now(UTC)
    consent = InterviewConsent(
        organization_id=invitation.organization_id,
        session_id=invitation.session_id,
        consent_type="interview_processing",
        notice_version=invitation.consent_notice.version,
        confirmation_method="candidate invitation self-service",
        decision=ConsentDecision(payload.decision),
        source=ConsentSource.candidate_self_service,
        notice_id=invitation.consent_notice_id,
        invitation_id=invitation.id,
        candidate_attested_at=now,
        recorded_by=None,
    )
    db.add(consent)
    if consent.decision == ConsentDecision.declined:
        purge_session_audio_and_redact_transcripts(
            db,
            session,
            actor_id=session.created_by,
            reason="Candidate declined interview processing consent",
            storage=PrivateFileStorage(get_settings().private_storage_root),
        )
    record_event(
        db,
        invitation,
        f"consent_{payload.decision}",
        actor_source="candidate",
        actor_id=None,
        request_id=request.state.request_id,
    )
    db.commit()
    db.refresh(consent)
    return CandidateConsentResponse(
        decision=consent.decision.value,
        notice_version=invitation.consent_notice.version,
        candidate_attested_at=consent.candidate_attested_at,
        revoked_at=consent.revoked_at,
    )


@candidate_router.post("/consent-revocation", response_model=CandidateConsentResponse)
def candidate_consent_revocation(
    payload: CandidateConsentRevoke,
    request: Request,
    principal: CandidateMutation,
    db: DbSession,
) -> CandidateConsentResponse:
    invitation = principal.invitation
    session = tenant_session_or_404(
        db,
        invitation.session_id,
        invitation.organization_id,
        for_update=True,
    )
    consent = db.scalar(
        select(InterviewConsent)
        .where(
            InterviewConsent.invitation_id == invitation.id,
            InterviewConsent.decision == ConsentDecision.accepted,
            InterviewConsent.revoked_at.is_(None),
        )
        .order_by(InterviewConsent.consented_at.desc(), InterviewConsent.id.desc())
        .with_for_update()
    )
    if consent is None:
        raise HTTPException(status_code=409, detail="No active candidate consent exists")
    revoke_consent(consent, actor_id=None, reason=payload.reason, session=session)
    purge_session_audio_and_redact_transcripts(
        db,
        session,
        actor_id=session.created_by,
        reason=payload.reason,
        storage=PrivateFileStorage(get_settings().private_storage_root),
    )
    record_event(
        db,
        invitation,
        "consent_revoked",
        actor_source="candidate",
        actor_id=None,
        request_id=request.state.request_id,
    )
    db.commit()
    return CandidateConsentResponse(
        decision=consent.decision.value,
        notice_version=invitation.consent_notice.version,
        candidate_attested_at=consent.candidate_attested_at,
        revoked_at=consent.revoked_at,
    )


@candidate_router.post(
    "/live/start", response_model=LiveInterviewResponse, status_code=status.HTTP_201_CREATED
)
def candidate_live_start(
    request: Request, principal: CandidateMutation, db: DbSession
) -> LiveInterviewResponse:
    return _live_response(
        start_live_interview(db, principal.invitation, request_id=request.state.request_id)
    )


@candidate_router.get("/live", response_model=LiveInterviewResponse)
def candidate_live_status(principal: CandidateAccess, db: DbSession) -> LiveInterviewResponse:
    invitation = principal.invitation
    if invitation.status != InvitationStatus.accepted:
        raise HTTPException(status_code=409, detail="The invitation has not been accepted")
    if active_candidate_consent(db, invitation) is None:
        raise HTTPException(status_code=409, detail="Active candidate consent is required")
    run = live_run_for_invitation(db, invitation)
    if run is None:
        raise HTTPException(status_code=404, detail="The live interview has not started")
    return _live_response(run)


@candidate_router.post("/live/transition", response_model=LiveInterviewResponse)
def candidate_live_transition(
    payload: LiveQuestionTransition,
    request: Request,
    principal: CandidateMutation,
    db: DbSession,
) -> LiveInterviewResponse:
    return _live_response(
        transition_question(
            db,
            principal.invitation,
            progress_id=payload.progress_id,
            action=payload.action,
            reason=payload.reason,
            request_id=request.state.request_id,
        )
    )


@candidate_router.post(
    "/audio", response_model=AudioAssetResponse, status_code=status.HTTP_202_ACCEPTED
)
async def candidate_audio_upload(
    request: Request,
    principal: CandidateMutation,
    db: DbSession,
    file: Annotated[UploadFile, File(...)],
    progress_id: Annotated[str, Form(min_length=36, max_length=36)],
) -> AudioAssetResponse:
    invitation = principal.invitation
    if invitation.status != InvitationStatus.accepted:
        raise HTTPException(status_code=409, detail="Accept the invitation before recording audio")
    consent = db.scalar(
        select(InterviewConsent).where(
            InterviewConsent.invitation_id == invitation.id,
            InterviewConsent.decision == ConsentDecision.accepted,
            InterviewConsent.revoked_at.is_(None),
        )
    )
    if consent is None:
        raise HTTPException(
            status_code=409,
            detail="Active candidate consent is required before recording audio",
        )
    settings = get_settings()
    validated = validate_wav_upload(
        filename=file.filename,
        content_type=file.content_type,
        content=await file.read(),
        max_size_bytes=settings.max_audio_size_bytes,
        max_duration_seconds=settings.max_audio_duration_seconds,
    )
    session = tenant_session_or_404(
        db, invitation.session_id, invitation.organization_id, for_update=True
    )
    consent = db.scalar(
        select(InterviewConsent).where(
            InterviewConsent.id == consent.id,
            InterviewConsent.decision == ConsentDecision.accepted,
            InterviewConsent.revoked_at.is_(None),
        )
    )
    if consent is None:
        raise HTTPException(status_code=409, detail="Candidate consent is no longer active")
    run = live_run_for_invitation(db, invitation, for_update=True)
    if run is None or run.status == LiveInterviewStatus.completed:
        raise HTTPException(status_code=409, detail="No active live interview exists")
    progress = db.scalar(
        select(InterviewQuestionProgress)
        .where(
            InterviewQuestionProgress.id == progress_id,
            InterviewQuestionProgress.live_run_id == run.id,
            InterviewQuestionProgress.organization_id == invitation.organization_id,
        )
        .with_for_update()
    )
    if progress is None:
        raise HTTPException(status_code=404, detail="Active interview question not found")
    if progress.state != LiveQuestionState.active:
        raise HTTPException(
            status_code=409,
            detail="Audio can only be submitted for the active question",
        )

    def mark_answered(asset) -> None:
        now = datetime.now(UTC)
        progress.state = LiveQuestionState.answered
        progress.audio_asset_id = asset.id
        progress.answered_at = now
        progress.attempt_count += 1
        advance_after_question(run, progress, now=now)
        record_event(
            db,
            invitation,
            "live_question_answered",
            actor_source="candidate",
            actor_id=None,
            request_id=request.state.request_id,
        )

    asset = persist_audio_upload(
        db,
        session=session,
        consent=consent,
        validated=validated,
        # Candidate identities are invitation-scoped rather than user rows. Retain the session
        # creator as the accountable database actor while the event records candidate submission.
        uploaded_by=session.created_by,
        event_message="Candidate audio validated and queued for local Whisper Tiny transcription.",
        before_commit=mark_answered,
    )
    return AudioAssetResponse.model_validate(asset)


@candidate_router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def candidate_logout(response: Response, principal: CandidateMutation, db: DbSession) -> None:
    principal.access.revoked_at = datetime.now(UTC)
    db.commit()
    response.delete_cookie(CANDIDATE_COOKIE, path="/api/v1/candidate-access")
