import enum
import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.session import Base


def new_id() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(UTC)


class Role(enum.StrEnum):
    owner = "owner"
    admin = "admin"
    recruiter = "recruiter"
    reviewer = "reviewer"


class ResumeStatus(enum.StrEnum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class CriterionCategory(enum.StrEnum):
    skill = "skill"
    experience = "experience"
    education = "education"
    project = "project"
    technical = "technical"
    domain = "domain"


class EvidenceState(enum.StrEnum):
    demonstrated = "demonstrated"
    partially_demonstrated = "partially_demonstrated"
    not_evidenced = "not_evidenced"
    requires_human_verification = "requires_human_verification"


class InterviewStatus(enum.StrEnum):
    draft = "draft"
    prepared = "prepared"
    ready = "ready"
    completed = "completed"
    cancelled = "cancelled"


class InvitationStatus(enum.StrEnum):
    pending = "pending"
    redeemed = "redeemed"
    accepted = "accepted"
    declined = "declined"
    revoked = "revoked"
    expired = "expired"


class ConsentDecision(enum.StrEnum):
    accepted = "accepted"
    declined = "declined"
    revoked = "revoked"


class ConsentSource(enum.StrEnum):
    candidate_self_service = "candidate_self_service"
    recruiter_attested = "recruiter_attested"


class NotificationStatus(enum.StrEnum):
    queued = "queued"
    sent = "sent"
    failed = "failed"


class BookingStatus(enum.StrEnum):
    proposed = "proposed"
    confirmed = "confirmed"
    rescheduled = "rescheduled"
    cancelled = "cancelled"
    completed = "completed"


class ExperimentStatus(enum.StrEnum):
    draft = "draft"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class ExecutionStatus(enum.StrEnum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    retrying = "retrying"
    cancelled = "cancelled"


class InterviewQuestionStatus(enum.StrEnum):
    proposed = "proposed"
    approved = "approved"
    retired = "retired"


class LiveInterviewStatus(enum.StrEnum):
    in_progress = "in_progress"
    completed = "completed"
    recovery_required = "recovery_required"


class LiveQuestionState(enum.StrEnum):
    pending = "pending"
    active = "active"
    answered = "answered"
    skipped = "skipped"
    recovery_required = "recovery_required"


class InterviewAudioStatus(enum.StrEnum):
    queued = "queued"
    processing = "processing"
    completed = "completed"
    failed = "failed"
    purged_on_revocation = "purged_on_revocation"


class InterviewTranscriptStatus(enum.StrEnum):
    proposed = "proposed"
    approved = "approved"
    redacted = "redacted"


class AnswerFindingState(enum.StrEnum):
    direct_evidence = "direct_evidence"
    related_evidence = "related_evidence"
    requires_human_verification = "requires_human_verification"
    not_evidenced = "not_evidenced"


class AnswerReviewDecision(enum.StrEnum):
    accepted = "accepted"
    rejected = "rejected"
    corrected = "corrected"


class InterviewSummaryStatus(enum.StrEnum):
    proposed = "proposed"
    approved = "approved"
    redacted = "redacted"


class Organization(Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(160))
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("user_id", "organization_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.recruiter)
    user: Mapped[User] = relationship()
    organization: Mapped[Organization] = relationship()


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200))
    location: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="draft")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    criteria_configurations: Mapped[list["EvaluationConfiguration"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    display_name: Mapped[str] = mapped_column(String(200), default="Processing resume")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    documents: Mapped[list["ResumeDocument"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )


class ResumeDocument(Base):
    __tablename__ = "resume_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    candidate: Mapped[Candidate] = relationship(back_populates="documents")
    versions: Mapped[list["ResumeVersion"]] = relationship(
        back_populates="document", cascade="all, delete-orphan"
    )


class ResumeVersion(Base):
    __tablename__ = "resume_versions"
    __table_args__ = (
        UniqueConstraint("organization_id", "content_hash", name="uq_resume_org_hash"),
        UniqueConstraint("document_id", "version_number", name="uq_resume_document_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[str] = mapped_column(
        ForeignKey("resume_documents.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    version_number: Mapped[int] = mapped_column(Integer)
    original_filename: Mapped[str] = mapped_column(String(255))
    media_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str] = mapped_column(String(500))
    status: Mapped[ResumeStatus] = mapped_column(
        Enum(ResumeStatus, name="resume_status"), default=ResumeStatus.queued, index=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    page_count: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(80))
    last_error: Mapped[str | None] = mapped_column(String(500))
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    document: Mapped[ResumeDocument] = relationship(back_populates="versions")
    profiles: Mapped[list["CandidateProfileVersion"]] = relationship(
        back_populates="resume_version", cascade="all, delete-orphan"
    )
    events: Mapped[list["ResumeProcessingEvent"]] = relationship(
        back_populates="resume_version", cascade="all, delete-orphan"
    )


class CandidateProfileVersion(Base):
    __tablename__ = "candidate_profile_versions"
    __table_args__ = (
        UniqueConstraint("resume_version_id", "schema_version", name="uq_profile_resume_schema"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="CASCADE"), index=True
    )
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0")
    extractor_name: Mapped[str] = mapped_column(String(80))
    profile_data: Mapped[dict[str, object]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resume_version: Mapped[ResumeVersion] = relationship(back_populates="profiles")
    evidence_spans: Mapped[list["EvidenceSpan"]] = relationship(
        back_populates="profile", cascade="all, delete-orphan"
    )


class EvidenceSpan(Base):
    __tablename__ = "evidence_spans"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="CASCADE"), index=True
    )
    profile_id: Mapped[str] = mapped_column(
        ForeignKey("candidate_profile_versions.id", ondelete="CASCADE"), index=True
    )
    field_path: Mapped[str] = mapped_column(String(200))
    page_number: Mapped[int] = mapped_column(Integer)
    snippet: Mapped[str] = mapped_column(String(500))
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    uncertainty: Mapped[float] = mapped_column(Float)
    profile: Mapped[CandidateProfileVersion] = relationship(back_populates="evidence_spans")


class ResumeProcessingEvent(Base):
    __tablename__ = "resume_processing_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[ResumeStatus] = mapped_column(Enum(ResumeStatus, name="resume_event_status"))
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    resume_version: Mapped[ResumeVersion] = relationship(back_populates="events")


class EvaluationConfiguration(Base):
    __tablename__ = "evaluation_configurations"
    __table_args__ = (
        UniqueConstraint("job_id", "version", name="uq_evaluation_config_job_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    checksum: Mapped[str] = mapped_column(String(64))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    job: Mapped[Job] = relationship(back_populates="criteria_configurations")
    criteria: Mapped[list["EvaluationCriterion"]] = relationship(
        back_populates="configuration",
        cascade="all, delete-orphan",
        order_by="EvaluationCriterion.created_at",
    )


class EvaluationCriterion(Base):
    __tablename__ = "evaluation_criteria"
    __table_args__ = (
        UniqueConstraint("configuration_id", "criterion_key", name="uq_config_criterion_key"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    configuration_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_configurations.id", ondelete="CASCADE"), index=True
    )
    criterion_key: Mapped[str] = mapped_column(String(36), index=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[CriterionCategory] = mapped_column(
        Enum(CriterionCategory, name="criterion_category")
    )
    weight: Mapped[float] = mapped_column(Float)
    is_required: Mapped[bool] = mapped_column(Boolean, default=False)
    terms: Mapped[list[str]] = mapped_column(JSON)
    related_terms: Mapped[list[str]] = mapped_column(JSON)
    minimum_years: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    configuration: Mapped[EvaluationConfiguration] = relationship(back_populates="criteria")


class CandidateEvaluation(Base):
    __tablename__ = "candidate_evaluations"
    __table_args__ = (
        UniqueConstraint(
            "candidate_id",
            "job_id",
            "configuration_id",
            "resume_version_id",
            "engine_version",
            name="uq_reproducible_candidate_evaluation",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    configuration_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_configurations.id", ondelete="RESTRICT"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="RESTRICT"), index=True
    )
    engine_version: Mapped[str] = mapped_column(String(80))
    embedding_model: Mapped[str] = mapped_column(String(120))
    total_score: Mapped[float | None] = mapped_column(Float)
    evidence_coverage: Mapped[float] = mapped_column(Float)
    latency_ms: Mapped[float] = mapped_column(Float)
    quality_metrics: Mapped[dict[str, object]] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    assessments: Mapped[list["CriterionAssessment"]] = relationship(
        back_populates="evaluation", cascade="all, delete-orphan"
    )


class CriterionAssessment(Base):
    __tablename__ = "criterion_assessments"
    __table_args__ = (
        UniqueConstraint("evaluation_id", "criterion_id", name="uq_evaluation_criterion"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    evaluation_id: Mapped[str] = mapped_column(
        ForeignKey("candidate_evaluations.id", ondelete="CASCADE"), index=True
    )
    criterion_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"), index=True
    )
    original_state: Mapped[EvidenceState] = mapped_column(
        Enum(EvidenceState, name="evidence_state")
    )
    original_score: Mapped[float | None] = mapped_column(Float)
    uncertainty: Mapped[float] = mapped_column(Float)
    explanation: Mapped[str] = mapped_column(Text)
    match_method: Mapped[str] = mapped_column(String(80))
    semantic_similarity: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    evaluation: Mapped[CandidateEvaluation] = relationship(back_populates="assessments")
    criterion: Mapped[EvaluationCriterion] = relationship()
    evidence: Mapped[list["AssessmentEvidence"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    reviews: Mapped[list["AssessmentReview"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )


class AssessmentEvidence(Base):
    __tablename__ = "assessment_evidence"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("criterion_assessments.id", ondelete="CASCADE"), index=True
    )
    evidence_span_id: Mapped[str] = mapped_column(
        ForeignKey("evidence_spans.id", ondelete="RESTRICT"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="RESTRICT"), index=True
    )
    field_path: Mapped[str] = mapped_column(String(200))
    page_number: Mapped[int] = mapped_column(Integer)
    snippet: Mapped[str] = mapped_column(String(500))
    start_offset: Mapped[int] = mapped_column(Integer)
    end_offset: Mapped[int] = mapped_column(Integer)
    match_type: Mapped[str] = mapped_column(String(40))
    similarity: Mapped[float | None] = mapped_column(Float)
    assessment: Mapped[CriterionAssessment] = relationship(back_populates="evidence")


class AssessmentReview(Base):
    __tablename__ = "assessment_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    assessment_id: Mapped[str] = mapped_column(
        ForeignKey("criterion_assessments.id", ondelete="CASCADE"), index=True
    )
    reviewer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    corrected_state: Mapped[EvidenceState | None] = mapped_column(
        Enum(EvidenceState, name="corrected_evidence_state")
    )
    corrected_score: Mapped[float | None] = mapped_column(Float)
    marked_for_verification: Mapped[bool] = mapped_column(Boolean, default=False)
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    assessment: Mapped[CriterionAssessment] = relationship(back_populates="reviews")


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    configuration_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_configurations.id", ondelete="RESTRICT"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="RESTRICT"), index=True
    )
    stage: Mapped[str] = mapped_column(String(80))
    interview_type: Mapped[str] = mapped_column(String(40), default="technical")
    difficulty: Mapped[str] = mapped_column(String(20), default="standard")
    competency_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    max_follow_up_questions: Mapped[int] = mapped_column(Integer, default=3)
    status: Mapped[InterviewStatus] = mapped_column(
        Enum(InterviewStatus, name="interview_status"),
        default=InterviewStatus.draft,
        index=True,
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(80), default="UTC")
    duration_minutes: Mapped[int | None] = mapped_column(Integer)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    candidate: Mapped[Candidate] = relationship()
    job: Mapped[Job] = relationship()
    configuration: Mapped[EvaluationConfiguration] = relationship()
    resume_version: Mapped[ResumeVersion] = relationship()
    interviewers: Mapped[list["InterviewSessionInterviewer"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    consents: Mapped[list["InterviewConsent"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    assessment_runs: Mapped[list["InterviewAssessmentRun"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    questions: Mapped[list["InterviewQuestion"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    audio_assets: Mapped[list["InterviewAudioAsset"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    transcript_segments: Mapped[list["InterviewTranscriptSegment"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    answer_evidence_runs: Mapped[list["InterviewAnswerEvidenceRun"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    answer_findings: Mapped[list["InterviewAnswerFinding"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    summaries: Mapped[list["InterviewSummary"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    invitations: Mapped[list["InterviewInvitation"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    live_runs: Mapped[list["InterviewLiveRun"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    availability_slots: Mapped[list["InterviewAvailabilitySlot"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    bookings: Mapped[list["InterviewBooking"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class InterviewSessionInterviewer(Base):
    __tablename__ = "interview_session_interviewers"
    __table_args__ = (UniqueConstraint("session_id", "user_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    assignment_role: Mapped[str] = mapped_column(String(32), default="interviewer")
    assigned_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="interviewers")
    user: Mapped[User] = relationship(foreign_keys=[user_id])


class InterviewConsent(Base):
    __tablename__ = "interview_consents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    consent_type: Mapped[str] = mapped_column(String(80), default="interview_processing")
    notice_version: Mapped[str] = mapped_column(String(40))
    confirmation_method: Mapped[str] = mapped_column(String(80))
    decision: Mapped[ConsentDecision] = mapped_column(
        Enum(ConsentDecision, name="consent_decision"), default=ConsentDecision.accepted
    )
    source: Mapped[ConsentSource] = mapped_column(
        Enum(ConsentSource, name="consent_source"), default=ConsentSource.recruiter_attested
    )
    notice_id: Mapped[str | None] = mapped_column(ForeignKey("consent_notices.id"), index=True)
    invitation_id: Mapped[str | None] = mapped_column(
        ForeignKey("interview_invitations.id"), index=True
    )
    candidate_attested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recorded_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    revocation_reason: Mapped[str | None] = mapped_column(Text)
    session: Mapped[InterviewSession] = relationship(back_populates="consents")


class ConsentNotice(Base):
    __tablename__ = "consent_notices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    version: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    purposes: Mapped[list[str]] = mapped_column(JSON)
    content_checksum: Mapped[str] = mapped_column(String(64), unique=True)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class InterviewInvitation(Base):
    __tablename__ = "interview_invitations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    consent_notice_id: Mapped[str] = mapped_column(
        ForeignKey("consent_notices.id", ondelete="RESTRICT"), index=True
    )
    token_digest: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    destination_email_normalized: Mapped[str] = mapped_column(String(320))
    destination_email_hash: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[InvitationStatus] = mapped_column(
        Enum(InvitationStatus, name="invitation_status"), index=True
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    redeemed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invitation_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invitation_declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    revocation_reason: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    session: Mapped[InterviewSession] = relationship(back_populates="invitations")
    candidate: Mapped[Candidate] = relationship()
    consent_notice: Mapped[ConsentNotice] = relationship()
    access_sessions: Mapped[list["CandidateAccessSession"]] = relationship(
        back_populates="invitation", cascade="all, delete-orphan"
    )
    notifications: Mapped[list["NotificationOutbox"]] = relationship(
        back_populates="invitation", cascade="all, delete-orphan"
    )
    bookings: Mapped[list["InterviewBooking"]] = relationship(
        back_populates="invitation", cascade="all, delete-orphan"
    )


class CandidateAccessSession(Base):
    __tablename__ = "candidate_access_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    invitation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_invitations.id", ondelete="CASCADE"), index=True
    )
    session_token_digest: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    csrf_token_digest: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    invitation: Mapped[InterviewInvitation] = relationship(back_populates="access_sessions")


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    invitation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_invitations.id", ondelete="CASCADE"), index=True
    )
    destination_email: Mapped[str] = mapped_column(String(320))
    template_name: Mapped[str] = mapped_column(String(80))
    safe_payload: Mapped[dict[str, object]] = mapped_column(JSON)
    status: Mapped[NotificationStatus] = mapped_column(
        Enum(NotificationStatus, name="notification_status"), index=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    invitation: Mapped[InterviewInvitation] = relationship(back_populates="notifications")


class InvitationAuditEvent(Base):
    __tablename__ = "invitation_audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    invitation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_invitations.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(80), index=True)
    actor_source: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[str | None] = mapped_column(String(36))
    request_id: Mapped[str | None] = mapped_column(String(100))
    notice_version: Mapped[str | None] = mapped_column(String(40))
    notice_checksum: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class InterviewAvailabilitySlot(Base):
    __tablename__ = "interview_availability_slots"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "session_id", "start_at", "end_at", name="uq_slot_session_time"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    timezone: Mapped[str] = mapped_column(String(80), default="Asia/Kolkata")
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    session: Mapped[InterviewSession] = relationship(back_populates="availability_slots")
    bookings: Mapped[list["InterviewBooking"]] = relationship(back_populates="slot")


class InterviewBooking(Base):
    __tablename__ = "interview_bookings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    invitation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_invitations.id", ondelete="CASCADE"), index=True
    )
    candidate_id: Mapped[str] = mapped_column(
        ForeignKey("candidates.id", ondelete="CASCADE"), index=True
    )
    slot_id: Mapped[str] = mapped_column(
        ForeignKey("interview_availability_slots.id", ondelete="RESTRICT"), index=True
    )
    replaces_booking_id: Mapped[str | None] = mapped_column(
        ForeignKey("interview_bookings.id", ondelete="RESTRICT"), index=True
    )
    status: Mapped[BookingStatus] = mapped_column(
        Enum(BookingStatus, name="booking_status"), index=True
    )
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(80), default="Asia/Kolkata")
    created_by_source: Mapped[str] = mapped_column(String(40))
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_by_source: Mapped[str | None] = mapped_column(String(40))
    cancelled_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    cancellation_reason: Mapped[str | None] = mapped_column(String(500))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    session: Mapped[InterviewSession] = relationship(back_populates="bookings")
    invitation: Mapped[InterviewInvitation] = relationship(back_populates="bookings")
    slot: Mapped[InterviewAvailabilitySlot] = relationship(back_populates="bookings")
    replaces_booking: Mapped["InterviewBooking | None"] = relationship(remote_side=[id])
    events: Mapped[list["InterviewBookingEvent"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan",
        order_by="InterviewBookingEvent.created_at",
    )


class InterviewBookingEvent(Base):
    __tablename__ = "interview_booking_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    invitation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_invitations.id", ondelete="CASCADE"), index=True
    )
    booking_id: Mapped[str] = mapped_column(
        ForeignKey("interview_bookings.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    actor_source: Mapped[str] = mapped_column(String(40))
    actor_id: Mapped[str | None] = mapped_column(String(36))
    request_id: Mapped[str | None] = mapped_column(String(100))
    idempotency_digest: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    booking: Mapped[InterviewBooking] = relationship(back_populates="events")


class InterviewAssessmentRun(Base):
    __tablename__ = "interview_assessment_runs"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "input_checksum", "engine_version", name="uq_interview_run_input"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    configuration_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_configurations.id", ondelete="RESTRICT"), index=True
    )
    resume_version_id: Mapped[str] = mapped_column(
        ForeignKey("resume_versions.id", ondelete="RESTRICT"), index=True
    )
    evaluation_id: Mapped[str | None] = mapped_column(
        ForeignKey("candidate_evaluations.id", ondelete="SET NULL"), index=True
    )
    engine_version: Mapped[str] = mapped_column(String(80))
    input_checksum: Mapped[str] = mapped_column(String(64))
    requested_provider: Mapped[str] = mapped_column(String(40), default="deterministic")
    provider_name: Mapped[str] = mapped_column(String(40), default="deterministic")
    model_name: Mapped[str | None] = mapped_column(String(160))
    prompt_template_version: Mapped[str] = mapped_column(String(40), default="phase-b-v1")
    output_schema_version: Mapped[str] = mapped_column(String(40), default="question-set-v1")
    output_checksum: Mapped[str | None] = mapped_column(String(64))
    generation_status: Mapped[str] = mapped_column(String(40), default="completed")
    validation_status: Mapped[str] = mapped_column(String(40), default="valid")
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    fallback_reason: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="assessment_runs")
    questions: Mapped[list["InterviewQuestion"]] = relationship(back_populates="assessment_run")


class InterviewQuestion(Base):
    __tablename__ = "interview_questions"
    __table_args__ = (UniqueConstraint("assessment_run_id", "criterion_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    assessment_run_id: Mapped[str] = mapped_column(
        ForeignKey("interview_assessment_runs.id", ondelete="CASCADE"), index=True
    )
    criterion_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    question_type: Mapped[str] = mapped_column(String(40))
    original_text: Mapped[str] = mapped_column(Text)
    purpose: Mapped[str] = mapped_column(Text, default="Job-relevant interview preparation")
    rationale: Mapped[str] = mapped_column(Text)
    expected_evidence_type: Mapped[str] = mapped_column(String(80), default="candidate_explanation")
    source_gap_state: Mapped[EvidenceState] = mapped_column(
        Enum(EvidenceState, name="interview_source_gap_state")
    )
    supporting_evidence_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    current_revision_number: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="questions")
    assessment_run: Mapped[InterviewAssessmentRun] = relationship(back_populates="questions")
    criterion: Mapped[EvaluationCriterion] = relationship()
    revisions: Mapped[list["InterviewQuestionRevision"]] = relationship(
        back_populates="question",
        cascade="all, delete-orphan",
        order_by="InterviewQuestionRevision.revision_number",
    )


class InterviewQuestionRevision(Base):
    __tablename__ = "interview_question_revisions"
    __table_args__ = (UniqueConstraint("question_id", "revision_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="CASCADE"), index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer)
    question_text: Mapped[str] = mapped_column(Text)
    status: Mapped[InterviewQuestionStatus] = mapped_column(
        Enum(InterviewQuestionStatus, name="interview_question_status"),
        default=InterviewQuestionStatus.proposed,
        index=True,
    )
    change_note: Mapped[str | None] = mapped_column(String(500))
    edited_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    question: Mapped[InterviewQuestion] = relationship(back_populates="revisions")


class InterviewLiveRun(Base):
    __tablename__ = "interview_live_runs"
    __table_args__ = (UniqueConstraint("invitation_id", name="uq_live_run_invitation"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    invitation_id: Mapped[str] = mapped_column(
        ForeignKey("interview_invitations.id", ondelete="CASCADE"), unique=True, index=True
    )
    status: Mapped[LiveInterviewStatus] = mapped_column(
        Enum(LiveInterviewStatus, name="live_interview_status"), index=True
    )
    current_position: Mapped[int] = mapped_column(Integer, default=1)
    approved_question_count: Mapped[int] = mapped_column(Integer)
    interview_type: Mapped[str] = mapped_column(String(40))
    difficulty: Mapped[str] = mapped_column(String(20))
    competency_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    max_follow_up_questions: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer, default=1)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    session: Mapped[InterviewSession] = relationship(back_populates="live_runs")
    invitation: Mapped[InterviewInvitation] = relationship()
    questions: Mapped[list["InterviewQuestionProgress"]] = relationship(
        back_populates="live_run",
        cascade="all, delete-orphan",
        order_by="InterviewQuestionProgress.position",
    )


class InterviewQuestionProgress(Base):
    __tablename__ = "interview_question_progress"
    __table_args__ = (
        UniqueConstraint("live_run_id", "question_id", name="uq_live_progress_question"),
        UniqueConstraint("live_run_id", "position", name="uq_live_progress_position"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    live_run_id: Mapped[str] = mapped_column(
        ForeignKey("interview_live_runs.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="RESTRICT"), index=True
    )
    question_revision_id: Mapped[str] = mapped_column(
        ForeignKey("interview_question_revisions.id", ondelete="RESTRICT"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    question_text: Mapped[str] = mapped_column(Text)
    state: Mapped[LiveQuestionState] = mapped_column(
        Enum(LiveQuestionState, name="live_question_state"), index=True
    )
    audio_asset_id: Mapped[str | None] = mapped_column(
        ForeignKey("interview_audio_assets.id", ondelete="SET NULL"), unique=True, index=True
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    recovery_reason: Mapped[str | None] = mapped_column(String(500))
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    skipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
    live_run: Mapped[InterviewLiveRun] = relationship(back_populates="questions")
    question: Mapped[InterviewQuestion] = relationship()
    question_revision: Mapped[InterviewQuestionRevision] = relationship()
    audio_asset: Mapped["InterviewAudioAsset | None"] = relationship()


class InterviewAudioAsset(Base):
    __tablename__ = "interview_audio_assets"
    __table_args__ = (
        UniqueConstraint(
            "organization_id", "session_id", "content_hash", name="uq_audio_org_sess_hash"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    consent_id: Mapped[str] = mapped_column(
        ForeignKey("interview_consents.id", ondelete="RESTRICT"), index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255))
    media_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    duration_seconds: Mapped[float | None] = mapped_column(Float)
    sample_rate: Mapped[int | None] = mapped_column(Integer)
    channels: Mapped[int | None] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    storage_key: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[InterviewAudioStatus] = mapped_column(
        Enum(InterviewAudioStatus, name="interview_audio_status"),
        default=InterviewAudioStatus.queued,
        index=True,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    error_code: Mapped[str | None] = mapped_column(String(80))
    last_error: Mapped[str | None] = mapped_column(String(500))
    model_name: Mapped[str] = mapped_column(String(160), default="openai/whisper-tiny")
    engine_version: Mapped[str] = mapped_column(String(80), default="whisper-transcript-v1")
    language: Mapped[str | None] = mapped_column(String(16))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    purge_reason: Mapped[str | None] = mapped_column(String(500))
    session: Mapped[InterviewSession] = relationship(back_populates="audio_assets")
    events: Mapped[list["InterviewAudioEvent"]] = relationship(
        back_populates="audio_asset",
        cascade="all, delete-orphan",
        order_by="InterviewAudioEvent.created_at",
    )
    segments: Mapped[list["InterviewTranscriptSegment"]] = relationship(
        back_populates="audio_asset",
        cascade="all, delete-orphan",
        order_by="InterviewTranscriptSegment.segment_index",
    )


class InterviewAudioEvent(Base):
    __tablename__ = "interview_audio_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    audio_asset_id: Mapped[str] = mapped_column(
        ForeignKey("interview_audio_assets.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[InterviewAudioStatus] = mapped_column(
        Enum(InterviewAudioStatus, name="interview_audio_event_status")
    )
    attempt: Mapped[int] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    audio_asset: Mapped[InterviewAudioAsset] = relationship(back_populates="events")


class InterviewTranscriptSegment(Base):
    __tablename__ = "interview_transcript_segments"
    __table_args__ = (UniqueConstraint("audio_asset_id", "segment_index"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    audio_asset_id: Mapped[str] = mapped_column(
        ForeignKey("interview_audio_assets.id", ondelete="CASCADE"), index=True
    )
    segment_index: Mapped[int] = mapped_column(Integer)
    start_seconds: Mapped[float] = mapped_column(Float)
    end_seconds: Mapped[float] = mapped_column(Float)
    original_text: Mapped[str] = mapped_column(Text)
    speaker_label: Mapped[str | None] = mapped_column(String(40))
    uncertainty: Mapped[float | None] = mapped_column(Float)
    current_revision_number: Mapped[int] = mapped_column(Integer, default=1)
    redacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="transcript_segments")
    audio_asset: Mapped[InterviewAudioAsset] = relationship(back_populates="segments")
    revisions: Mapped[list["InterviewTranscriptRevision"]] = relationship(
        back_populates="segment",
        cascade="all, delete-orphan",
        order_by="InterviewTranscriptRevision.revision_number",
    )
    links: Mapped[list["InterviewTranscriptLink"]] = relationship(
        back_populates="segment", cascade="all, delete-orphan"
    )


class InterviewTranscriptRevision(Base):
    __tablename__ = "interview_transcript_revisions"
    __table_args__ = (UniqueConstraint("segment_id", "revision_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    segment_id: Mapped[str] = mapped_column(
        ForeignKey("interview_transcript_segments.id", ondelete="CASCADE"), index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[InterviewTranscriptStatus] = mapped_column(
        Enum(InterviewTranscriptStatus, name="interview_transcript_status"),
        default=InterviewTranscriptStatus.proposed,
        index=True,
    )
    change_note: Mapped[str | None] = mapped_column(String(500))
    edited_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    segment: Mapped[InterviewTranscriptSegment] = relationship(back_populates="revisions")


class InterviewTranscriptLink(Base):
    __tablename__ = "interview_transcript_links"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    segment_id: Mapped[str] = mapped_column(
        ForeignKey("interview_transcript_segments.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str | None] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="SET NULL"), index=True
    )
    criterion_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"), index=True
    )
    linked_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    segment: Mapped[InterviewTranscriptSegment] = relationship(back_populates="links")


class InterviewAnswerEvidenceRun(Base):
    __tablename__ = "interview_answer_evidence_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    configuration_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_configurations.id", ondelete="RESTRICT"), index=True
    )
    engine_version: Mapped[str] = mapped_column(String(80), default="answer-evidence-v1")
    input_checksum: Mapped[str] = mapped_column(String(64))
    requested_provider: Mapped[str] = mapped_column(String(40), default="deterministic")
    provider_name: Mapped[str] = mapped_column(String(40), default="deterministic")
    model_name: Mapped[str | None] = mapped_column(String(160))
    prompt_template_version: Mapped[str] = mapped_column(String(40), default="answer-evidence-v1")
    output_schema_version: Mapped[str] = mapped_column(String(40), default="answer-findings-v1")
    output_checksum: Mapped[str | None] = mapped_column(String(64))
    validation_status: Mapped[str] = mapped_column(String(40), default="valid")
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    fallback_reason: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="answer_evidence_runs")
    findings: Mapped[list["InterviewAnswerFinding"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class InterviewAnswerFinding(Base):
    __tablename__ = "interview_answer_findings"
    __table_args__ = (UniqueConstraint("run_id", "question_id"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    run_id: Mapped[str] = mapped_column(
        ForeignKey("interview_answer_evidence_runs.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[str] = mapped_column(
        ForeignKey("interview_questions.id", ondelete="CASCADE"), index=True
    )
    criterion_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_criteria.id", ondelete="RESTRICT"), index=True
    )
    finding_state: Mapped[AnswerFindingState] = mapped_column(
        Enum(AnswerFindingState, name="answer_finding_state"), index=True
    )
    summary: Mapped[str] = mapped_column(Text)
    matched_terms: Mapped[list[str]] = mapped_column(JSON, default=list)
    matched_related_terms: Mapped[list[str]] = mapped_column(JSON, default=list)
    missing_terms: Mapped[list[str]] = mapped_column(JSON, default=list)
    similarity: Mapped[float | None] = mapped_column(Float)
    uncertainty: Mapped[float] = mapped_column(Float, default=1.0)
    supporting_segment_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    redacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="answer_findings")
    run: Mapped[InterviewAnswerEvidenceRun] = relationship(back_populates="findings")
    reviews: Mapped[list["InterviewAnswerFindingReview"]] = relationship(
        back_populates="finding",
        cascade="all, delete-orphan",
        order_by="InterviewAnswerFindingReview.created_at",
    )


class InterviewAnswerFindingReview(Base):
    __tablename__ = "interview_answer_finding_reviews"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    finding_id: Mapped[str] = mapped_column(
        ForeignKey("interview_answer_findings.id", ondelete="CASCADE"), index=True
    )
    reviewer_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    decision: Mapped[AnswerReviewDecision] = mapped_column(
        Enum(AnswerReviewDecision, name="answer_review_decision")
    )
    corrected_state: Mapped[AnswerFindingState | None] = mapped_column(
        Enum(AnswerFindingState, name="answer_finding_state")
    )
    corrected_summary: Mapped[str | None] = mapped_column(Text)
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    finding: Mapped[InterviewAnswerFinding] = relationship(back_populates="reviews")


class InterviewSummary(Base):
    __tablename__ = "interview_summaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    session_id: Mapped[str] = mapped_column(
        ForeignKey("interview_sessions.id", ondelete="CASCADE"), index=True
    )
    answer_evidence_run_id: Mapped[str] = mapped_column(
        ForeignKey("interview_answer_evidence_runs.id", ondelete="RESTRICT"), index=True
    )
    engine_version: Mapped[str] = mapped_column(String(80), default="interview-summary-v1")
    input_checksum: Mapped[str] = mapped_column(String(64))
    output_checksum: Mapped[str] = mapped_column(String(64))
    requested_provider: Mapped[str] = mapped_column(String(40), default="deterministic")
    provider_name: Mapped[str] = mapped_column(String(40), default="deterministic")
    model_name: Mapped[str | None] = mapped_column(String(160))
    prompt_template_version: Mapped[str] = mapped_column(String(40), default="interview-summary-v1")
    output_schema_version: Mapped[str] = mapped_column(String(40), default="interview-summary-v1")
    validation_status: Mapped[str] = mapped_column(String(40), default="valid")
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    fallback_reason: Mapped[str | None] = mapped_column(String(500))
    current_revision_number: Mapped[int] = mapped_column(Integer, default=1)
    redacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    redaction_reason: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    session: Mapped[InterviewSession] = relationship(back_populates="summaries")
    revisions: Mapped[list["InterviewSummaryRevision"]] = relationship(
        back_populates="summary",
        cascade="all, delete-orphan",
        order_by="InterviewSummaryRevision.revision_number",
    )


class InterviewSummaryRevision(Base):
    __tablename__ = "interview_summary_revisions"
    __table_args__ = (UniqueConstraint("summary_id", "revision_number"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    summary_id: Mapped[str] = mapped_column(
        ForeignKey("interview_summaries.id", ondelete="CASCADE"), index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer)
    summary_text: Mapped[str] = mapped_column(Text)
    structured_payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[InterviewSummaryStatus] = mapped_column(
        Enum(InterviewSummaryStatus, name="interview_summary_status"),
        default=InterviewSummaryStatus.proposed,
        index=True,
    )
    change_note: Mapped[str | None] = mapped_column(String(500))
    edited_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    summary: Mapped[InterviewSummary] = relationship(back_populates="revisions")


class EvaluationExperiment(Base):
    __tablename__ = "evaluation_experiments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")
    objective: Mapped[str] = mapped_column(Text, default="")
    dataset_id: Mapped[str] = mapped_column(String(80), default="evaluation-gold")
    dataset_version: Mapped[str] = mapped_column(String(80))
    providers: Mapped[list[str]] = mapped_column(JSON)
    configuration: Mapped[dict] = mapped_column(JSON, default=dict)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    runs: Mapped[list["EvaluationExperimentRun"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        order_by="EvaluationExperimentRun.created_at",
    )
    events: Mapped[list["EvaluationExperimentEvent"]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        order_by="EvaluationExperimentEvent.created_at",
    )


class EvaluationExperimentRun(Base):
    __tablename__ = "evaluation_experiment_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_experiments.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[ExperimentStatus] = mapped_column(
        Enum(ExperimentStatus, name="experiment_status"), index=True
    )
    provider_metadata: Mapped[dict] = mapped_column(JSON, default=dict)
    metrics: Mapped[dict | None] = mapped_column(JSON)
    result_artifact: Mapped[dict | None] = mapped_column(JSON)
    reproducibility: Mapped[dict] = mapped_column(JSON, default=dict)
    error_code: Mapped[str | None] = mapped_column(String(80))
    error_message: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    experiment: Mapped[EvaluationExperiment] = relationship(back_populates="runs")


class EvaluationExperimentEvent(Base):
    __tablename__ = "evaluation_experiment_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    experiment_id: Mapped[str] = mapped_column(
        ForeignKey("evaluation_experiments.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(40), index=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    request_id: Mapped[str | None] = mapped_column(String(80))
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    experiment: Mapped[EvaluationExperiment] = relationship(back_populates="events")


class WorkflowExecution(Base):
    __tablename__ = "workflow_executions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    workflow_type: Mapped[str] = mapped_column(String(80), index=True)
    workflow_name: Mapped[str] = mapped_column(String(160))
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus, name="execution_status"), index=True
    )
    actor_type: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[str | None] = mapped_column(String(36), index=True)
    related_entities: Mapped[dict] = mapped_column(JSON, default=dict)
    correlation_id: Mapped[str | None] = mapped_column(String(100), index=True)
    parent_execution_id: Mapped[str | None] = mapped_column(
        ForeignKey("workflow_executions.id", ondelete="SET NULL"), index=True
    )
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    provider_name: Mapped[str | None] = mapped_column(String(80))
    model_name: Mapped[str | None] = mapped_column(String(160))
    failure_category: Mapped[str | None] = mapped_column(String(80))
    error_summary: Mapped[str | None] = mapped_column(String(500))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True
    )
    events: Mapped[list["WorkflowExecutionEvent"]] = relationship(
        back_populates="execution",
        cascade="all, delete-orphan",
        order_by="WorkflowExecutionEvent.created_at",
    )


class WorkflowExecutionEvent(Base):
    __tablename__ = "workflow_execution_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    organization_id: Mapped[str] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    execution_id: Mapped[str] = mapped_column(
        ForeignKey("workflow_executions.id", ondelete="CASCADE"), index=True
    )
    event_type: Mapped[str] = mapped_column(String(50), index=True)
    actor_type: Mapped[str] = mapped_column(String(30))
    actor_id: Mapped[str | None] = mapped_column(String(36))
    attempt: Mapped[int] = mapped_column(Integer, default=0)
    safe_details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    execution: Mapped[WorkflowExecution] = relationship(back_populates="events")
