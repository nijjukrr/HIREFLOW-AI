from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.app.db.models import EvidenceState, InterviewQuestionStatus, InterviewStatus


class InterviewCreate(BaseModel):
    candidate_id: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    stage: str = Field(min_length=2, max_length=80)
    interview_type: Literal["technical", "behavioral", "competency", "mixed"] = "technical"
    difficulty: Literal["foundational", "standard", "advanced"] = "standard"
    competency_ids: list[str] = Field(default_factory=list, max_length=25)
    max_follow_up_questions: int = Field(default=3, ge=0, le=10)
    scheduled_at: datetime | None = None
    timezone: str = Field(default="UTC", min_length=1, max_length=80)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    notes: str | None = Field(default=None, max_length=10_000)
    interviewer_ids: list[str] = Field(default_factory=list, max_length=25)

    @model_validator(mode="after")
    def unique_interviewers(self) -> "InterviewCreate":
        if len(self.interviewer_ids) != len(set(self.interviewer_ids)):
            raise ValueError("Interviewer IDs must be unique")
        if len(self.competency_ids) != len(set(self.competency_ids)):
            raise ValueError("Competency IDs must be unique")
        return self


class InterviewUpdate(BaseModel):
    stage: str | None = Field(default=None, min_length=2, max_length=80)
    interview_type: Literal["technical", "behavioral", "competency", "mixed"] | None = None
    difficulty: Literal["foundational", "standard", "advanced"] | None = None
    competency_ids: list[str] | None = Field(default=None, max_length=25)
    max_follow_up_questions: int | None = Field(default=None, ge=0, le=10)
    scheduled_at: datetime | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=80)
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    notes: str | None = Field(default=None, max_length=10_000)
    status: InterviewStatus | None = None

    @model_validator(mode="after")
    def unique_competencies(self) -> "InterviewUpdate":
        if self.competency_ids is not None and len(self.competency_ids) != len(
            set(self.competency_ids)
        ):
            raise ValueError("Competency IDs must be unique")
        return self


class InterviewerAssignment(BaseModel):
    user_id: str = Field(min_length=1)
    assignment_role: str = Field(default="interviewer", pattern="^(lead|interviewer|observer)$")


class InterviewerResponse(BaseModel):
    id: str
    user_id: str
    full_name: str
    assignment_role: str
    created_at: datetime


class ConsentCreate(BaseModel):
    consent_type: str = Field(default="interview_processing", min_length=2, max_length=80)
    notice_version: str = Field(min_length=1, max_length=40)
    confirmation_method: str = Field(min_length=2, max_length=80)


class ConsentRevoke(BaseModel):
    reason: str = Field(min_length=2, max_length=2_000)


class ConsentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    consent_type: str
    notice_version: str
    confirmation_method: str
    decision: str
    source: str
    notice_id: str | None
    invitation_id: str | None
    candidate_attested_at: datetime | None
    recorded_by: str | None
    consented_at: datetime
    revoked_at: datetime | None
    revoked_by: str | None
    revocation_reason: str | None


class QuestionRevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    revision_number: int
    question_text: str
    status: InterviewQuestionStatus
    change_note: str | None
    edited_by: str
    created_at: datetime


class InterviewQuestionResponse(BaseModel):
    id: str
    assessment_run_id: str
    criterion_id: str
    criterion_name: str
    position: int
    question_type: str
    original_text: str
    purpose: str
    rationale: str
    expected_evidence_type: str
    source_gap_state: EvidenceState
    supporting_evidence_ids: list[str]
    current_revision_number: int
    current_revision: QuestionRevisionResponse
    revisions: list[QuestionRevisionResponse]


class QuestionRevisionCreate(BaseModel):
    question_text: str | None = Field(default=None, min_length=10, max_length=2_000)
    status: InterviewQuestionStatus | None = None
    change_note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def has_change(self) -> "QuestionRevisionCreate":
        if self.question_text is None and self.status is None:
            raise ValueError("Question text or status is required")
        return self


class AssessmentRunResponse(BaseModel):
    id: str
    configuration_id: str
    resume_version_id: str
    evaluation_id: str | None
    engine_version: str
    input_checksum: str
    output_checksum: str | None
    requested_provider: str
    provider_name: str
    model_name: str | None
    prompt_template_version: str
    output_schema_version: str
    generation_status: str
    validation_status: str
    latency_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
    fallback_reason: str | None
    created_at: datetime


class QuestionGenerationRequest(BaseModel):
    provider: Literal["deterministic", "gemini"] = "deterministic"
    question_count: int | None = Field(default=None, ge=1, le=25)
    focus: str | None = Field(default=None, max_length=500)
    fallback_to_deterministic: bool = False


class QuestionProviderAvailability(BaseModel):
    deterministic: bool = True
    gemini_enabled: bool
    gemini_configured: bool
    gemini_model: str | None


class InterviewSummaryResponse(BaseModel):
    id: str
    candidate_id: str
    candidate_name: str
    job_id: str
    job_title: str
    configuration_id: str
    configuration_version: int
    resume_version_id: str
    resume_version_number: int
    stage: str
    interview_type: str
    difficulty: str
    competency_ids: list[str]
    max_follow_up_questions: int
    status: InterviewStatus
    scheduled_at: datetime | None
    timezone: str
    duration_minutes: int | None
    notes: str | None
    active_consent: bool
    question_count: int
    approved_question_count: int
    created_at: datetime
    updated_at: datetime


class InterviewDetailResponse(InterviewSummaryResponse):
    interviewers: list[InterviewerResponse]
    consents: list[ConsentResponse]
    assessment_runs: list[AssessmentRunResponse]
    questions: list[InterviewQuestionResponse]


class AudioEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    attempt: int
    message: str
    created_at: datetime


class AudioAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    consent_id: str
    original_filename: str
    media_type: str
    size_bytes: int
    duration_seconds: float | None
    sample_rate: int | None
    channels: int | None
    status: str
    attempt_count: int
    max_attempts: int
    error_code: str | None
    last_error: str | None
    model_name: str
    engine_version: str
    language: str | None
    latency_ms: int | None
    created_at: datetime
    processed_at: datetime | None
    purged_at: datetime | None
    purge_reason: str | None
    events: list[AudioEventResponse] = Field(default_factory=list)


class TranscriptRevisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    revision_number: int
    text: str
    status: str
    change_note: str | None
    edited_by: str
    created_at: datetime


class TranscriptLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    segment_id: str
    question_id: str | None
    criterion_id: str
    linked_by: str
    note: str | None
    created_at: datetime


class TranscriptLinkCreate(BaseModel):
    segment_id: str = Field(min_length=1)
    question_id: str | None = None
    criterion_id: str = Field(min_length=1)
    note: str | None = Field(default=None, max_length=500)


class TranscriptSegmentResponse(BaseModel):
    id: str
    audio_asset_id: str
    segment_index: int
    start_seconds: float
    end_seconds: float
    speaker_label: str | None
    uncertainty: float | None
    current_revision_number: int
    current_revision: TranscriptRevisionResponse
    redacted_at: datetime | None
    revisions: list[TranscriptRevisionResponse]
    links: list[TranscriptLinkResponse]


class TranscriptSegmentRevisionCreate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=10_000)
    status: Literal["proposed", "approved", "redacted"] | None = None
    speaker_label: str | None = Field(default=None, max_length=40)
    change_note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def require_change(self) -> "TranscriptSegmentRevisionCreate":
        if self.text is None and self.status is None and self.speaker_label is None:
            raise ValueError("Provide updated text, status, or speaker_label")
        return self


class InterviewTranscriptResponse(BaseModel):
    session_id: str
    disclaimer: str
    has_active_consent: bool
    audio_assets: list[AudioAssetResponse]
    segments: list[TranscriptSegmentResponse]


class AnswerEvidenceAnalyzeRequest(BaseModel):
    provider: Literal["deterministic", "gemini"] = "deterministic"
    fallback_to_deterministic: bool = True


class AnswerFindingReviewCreate(BaseModel):
    decision: Literal["accepted", "rejected", "corrected"]
    corrected_state: Literal[
        "direct_evidence",
        "related_evidence",
        "requires_human_verification",
        "not_evidenced",
    ] | None = None
    corrected_summary: str | None = Field(default=None, min_length=2, max_length=1_500)
    comment: str = Field(min_length=2, max_length=2_000)


class AnswerFindingReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reviewer_id: str
    decision: str
    corrected_state: str | None
    corrected_summary: str | None
    comment: str
    created_at: datetime


class AnswerEvidenceSegmentRef(BaseModel):
    segment_id: str
    start_seconds: float
    end_seconds: float
    text: str


class AnswerFindingResponse(BaseModel):
    id: str
    question_id: str
    question_text: str
    criterion_id: str
    criterion_name: str
    original_state: str
    effective_state: str
    summary: str
    matched_terms: list[str]
    matched_related_terms: list[str]
    missing_terms: list[str]
    similarity: float | None
    uncertainty: float
    segments: list[AnswerEvidenceSegmentRef]
    redacted_at: datetime | None
    reviews: list[AnswerFindingReviewResponse]


class AnswerEvidenceRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    engine_version: str
    input_checksum: str
    output_checksum: str | None
    requested_provider: str
    provider_name: str
    model_name: str | None
    prompt_template_version: str
    output_schema_version: str
    validation_status: str
    latency_ms: int | None
    fallback_reason: str | None
    created_at: datetime


class InterviewAnswerEvidenceResponse(BaseModel):
    session_id: str
    has_active_consent: bool
    disclaimer: str
    run: AnswerEvidenceRunResponse | None
    findings: list[AnswerFindingResponse]


class InterviewSummaryGenerateRequest(BaseModel):
    provider: Literal["deterministic", "gemini"] = "deterministic"
    fallback_to_deterministic: bool = True


class InterviewSummaryRevisionCreate(BaseModel):
    summary_text: str | None = Field(default=None, min_length=5, max_length=10_000)
    status: Literal["proposed", "approved"] | None = None
    change_note: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def require_change(self) -> "InterviewSummaryRevisionCreate":
        if self.summary_text is None and self.status is None:
            raise ValueError("Provide updated summary_text or status")
        if self.summary_text is not None and self.status == "approved":
            raise ValueError("Edit and approval must be recorded as separate revisions")
        return self


class InterviewSummaryRevisionResponse(BaseModel):
    id: str
    revision_number: int
    summary_text: str
    structured_payload: dict
    status: str
    change_note: str | None
    edited_by: str
    created_at: datetime


class InterviewSummaryDetailResponse(BaseModel):
    id: str
    answer_evidence_run_id: str
    engine_version: str
    input_checksum: str
    output_checksum: str
    requested_provider: str
    provider_name: str
    model_name: str | None
    prompt_template_version: str
    output_schema_version: str
    validation_status: str
    latency_ms: int | None
    fallback_reason: str | None
    is_stale: bool
    current_revision_number: int
    current_revision: InterviewSummaryRevisionResponse
    revisions: list[InterviewSummaryRevisionResponse]
    redacted_at: datetime | None
    redaction_reason: str | None
    created_at: datetime


class InterviewSummaryWrapperResponse(BaseModel):
    session_id: str
    has_active_consent: bool
    disclaimer: str
    summary: InterviewSummaryDetailResponse | None
