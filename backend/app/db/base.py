from backend.app.db.models import (  # noqa: F401
    AssessmentEvidence,
    AssessmentReview,
    Candidate,
    CandidateEvaluation,
    CandidateProfileVersion,
    CriterionAssessment,
    EvaluationConfiguration,
    EvaluationCriterion,
    EvidenceSpan,
    InterviewAssessmentRun,
    InterviewConsent,
    InterviewQuestion,
    InterviewQuestionRevision,
    InterviewSession,
    InterviewSessionInterviewer,
    InvitationAuditEvent,
    Job,
    Membership,
    Organization,
    ResumeDocument,
    ResumeProcessingEvent,
    ResumeVersion,
    User,
)
from backend.app.db.session import Base

__all__ = ["Base"]
