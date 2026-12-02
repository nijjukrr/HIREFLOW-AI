from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.db.models import CriterionCategory, EvidenceState

PROHIBITED_CRITERIA_TERMS = {
    "age",
    "race",
    "ethnicity",
    "religion",
    "gender",
    "sex",
    "pregnancy",
    "disability",
    "marital",
    "sexual orientation",
    "emotion",
    "personality",
    "honesty",
    "eye contact",
    "facial movement",
    "body language",
    "voice confidence",
}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CriterionPayload(StrictModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=10, max_length=2_000)
    category: CriterionCategory
    weight: float = Field(gt=0, le=100)
    is_required: bool = False
    terms: list[str] = Field(min_length=1, max_length=30)
    related_terms: list[str] = Field(default_factory=list, max_length=50)
    minimum_years: float | None = Field(default=None, ge=0, le=60)

    @field_validator("terms", "related_terms")
    @classmethod
    def normalize_terms(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        seen: set[str] = set()
        for raw in values:
            value = " ".join(raw.strip().split())
            if not value or len(value) > 120:
                raise ValueError("Each evaluation term must contain 1 to 120 characters")
            key = value.casefold()
            if key not in seen:
                seen.add(key)
                normalized.append(value)
        return normalized

    @model_validator(mode="after")
    def validate_responsible_scope(self):
        content = " ".join(
            [self.name, self.description, *self.terms, *self.related_terms]
        ).casefold()
        tokens = set(content.replace("-", " ").split())
        for prohibited in PROHIBITED_CRITERIA_TERMS:
            matched = prohibited in content if " " in prohibited else prohibited in tokens
            if matched:
                raise ValueError(f"Evaluation criteria cannot assess {prohibited}")
        if self.minimum_years is not None and self.category != CriterionCategory.experience:
            raise ValueError("minimum_years is only valid for experience criteria")
        return self


class CriterionUpdate(StrictModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, min_length=10, max_length=2_000)
    category: CriterionCategory | None = None
    weight: float | None = Field(default=None, gt=0, le=100)
    is_required: bool | None = None
    terms: list[str] | None = Field(default=None, min_length=1, max_length=30)
    related_terms: list[str] | None = Field(default=None, max_length=50)
    minimum_years: float | None = Field(default=None, ge=0, le=60)


class CriterionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: str
    category: CriterionCategory
    weight: float
    normalized_weight: float
    is_required: bool
    terms: list[str]
    related_terms: list[str]
    minimum_years: float | None


class CriteriaConfigurationResponse(BaseModel):
    id: str
    job_id: str
    version: int
    checksum: str
    total_weight: float
    criteria: list[CriterionResponse]
    created_at: datetime


class EvaluationRequest(StrictModel):
    job_id: str
    candidate_id: str


class AssessmentEvidenceResponse(BaseModel):
    id: str
    resume_version_id: str
    field_path: str
    page_number: int
    snippet: str
    start_offset: int
    end_offset: int
    match_type: str
    similarity: float | None


class ReviewCreate(StrictModel):
    corrected_state: EvidenceState | None = None
    corrected_score: float | None = Field(default=None, ge=0, le=1)
    marked_for_verification: bool = False
    comment: str = Field(min_length=2, max_length=2_000)

    @model_validator(mode="after")
    def validate_score_state(self):
        if (
            self.corrected_state
            in {
                EvidenceState.not_evidenced,
                EvidenceState.requires_human_verification,
            }
            and self.corrected_score is not None
        ):
            raise ValueError("Unscored evidence states cannot have a numerical score")
        return self


class ReviewResponse(BaseModel):
    id: str
    reviewer_id: str
    corrected_state: EvidenceState | None
    corrected_score: float | None
    marked_for_verification: bool
    comment: str
    created_at: datetime


class AssessmentResponse(BaseModel):
    id: str
    criterion_id: str
    criterion_name: str
    criterion_description: str
    category: CriterionCategory
    weight: float
    normalized_weight: float
    is_required: bool
    original_state: EvidenceState
    original_score: float | None
    effective_state: EvidenceState
    effective_score: float | None
    uncertainty: float
    explanation: str
    match_method: str
    semantic_similarity: float | None
    evidence: list[AssessmentEvidenceResponse]
    reviews: list[ReviewResponse]


class EvaluationResponse(BaseModel):
    id: str
    job_id: str
    job_title: str
    candidate_id: str
    candidate_name: str
    criteria_version: int
    criteria_checksum: str
    engine_version: str
    embedding_model: str
    total_score: float | None
    evidence_coverage: float
    latency_ms: float
    quality_metrics: dict[str, object]
    created_at: datetime
    assessments: list[AssessmentResponse]


class EvaluationSummaryResponse(BaseModel):
    id: str
    job_id: str
    candidate_id: str
    candidate_name: str
    total_score: float | None
    evidence_coverage: float
    criteria_version: int
    created_at: datetime


class ComparisonCandidateCell(BaseModel):
    candidate_id: str
    candidate_name: str
    state: EvidenceState
    score: float | None
    explanation: str
    evidence: list[AssessmentEvidenceResponse]


class ComparisonCriterionRow(BaseModel):
    criterion_id: str
    criterion_name: str
    weight: float
    candidates: list[ComparisonCandidateCell]


class CandidateComparisonResponse(BaseModel):
    job_id: str
    job_title: str
    disclaimer: str
    criteria: list[ComparisonCriterionRow]


class CandidateComparisonRequest(StrictModel):
    job_id: str
    candidate_ids: list[str] = Field(min_length=2, max_length=10)

    @field_validator("candidate_ids")
    @classmethod
    def unique_candidates(cls, values: list[str]) -> list[str]:
        if len(values) != len(set(values)):
            raise ValueError("Candidates must be unique")
        return values


class SkillGapSummary(BaseModel):
    demonstrated: int
    partially_demonstrated: int
    requires_human_verification: int
    not_evidenced: int
    required_gaps_count: int
    total_requirements: int


class SkillGapItem(BaseModel):
    assessment_id: str
    criterion_id: str
    criterion_name: str
    criterion_description: str
    category: CriterionCategory
    weight: float
    normalized_weight: float
    is_required: bool
    original_state: EvidenceState
    effective_state: EvidenceState
    uncertainty: float
    semantic_similarity: float | None
    match_method: str
    explanation: str
    matched_terms: list[str]
    matched_related_terms: list[str]
    missing_terms: list[str]
    evidence: list[AssessmentEvidenceResponse]
    reviews: list[ReviewResponse]


class SkillGapGroups(BaseModel):
    demonstrated: list[SkillGapItem]
    partially_demonstrated: list[SkillGapItem]
    requires_human_verification: list[SkillGapItem]
    not_evidenced: list[SkillGapItem]


class SkillGapReportResponse(BaseModel):
    evaluation_id: str
    job_id: str
    job_title: str
    candidate_id: str
    candidate_name: str
    criteria_version: int
    latest_criteria_version: int
    resume_version_id: str
    engine_version: str
    embedding_model: str
    is_stale: bool
    stale_reason: str | None
    disclaimer: str
    summary: SkillGapSummary
    groups: SkillGapGroups
    created_at: datetime
