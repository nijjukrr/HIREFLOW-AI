from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class InvitationCreate(BaseModel):
    delivery_email: EmailStr
    expires_in_hours: int = Field(default=72, ge=1, le=720)
    consent_notice_version: str = Field(
        default="interview-processing-v1", min_length=1, max_length=40
    )


class InvitationRevoke(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


class InvitationResponse(BaseModel):
    id: str
    status: str
    destination_email_masked: str
    consent_notice_version: str
    expires_at: datetime
    redeemed_at: datetime | None
    invitation_accepted_at: datetime | None
    invitation_declined_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime
    notification_status: str
    invitation_url: str | None = None


class TokenExchange(BaseModel):
    token: str = Field(min_length=32, max_length=512)


class CandidateExchangeResponse(BaseModel):
    csrf_token: str
    expires_at: datetime


class CandidateInterviewResponse(BaseModel):
    organization_name: str
    candidate_display_name: str
    destination_email_masked: str
    job_title: str
    stage: str
    interview_type: str
    scheduled_at: datetime | None
    timezone: str
    duration_minutes: int | None
    invitation_status: str
    consent_status: str


class CandidateDecision(BaseModel):
    decision: Literal["accepted", "declined"]


class ConsentNoticeResponse(BaseModel):
    version: str
    title: str
    body: str
    purposes: list[str]
    content_checksum: str


class CandidateConsentResponse(BaseModel):
    decision: str
    notice_version: str
    candidate_attested_at: datetime | None
    revoked_at: datetime | None


class CandidateConsentRevoke(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


class LiveQuestionResponse(BaseModel):
    id: str
    position: int
    question_text: str | None
    state: str
    attempt_count: int
    has_recording: bool
    recovery_reason: str | None


class LiveInterviewResponse(BaseModel):
    id: str
    status: str
    current_position: int
    approved_question_count: int
    interview_type: str
    difficulty: str
    max_follow_up_questions: int
    started_at: datetime
    completed_at: datetime | None
    version: int
    questions: list[LiveQuestionResponse]
    current_question: LiveQuestionResponse | None


class LiveQuestionTransition(BaseModel):
    progress_id: str = Field(min_length=36, max_length=36)
    action: Literal["skip", "recovery", "retry"]
    reason: str | None = Field(default=None, max_length=500)
