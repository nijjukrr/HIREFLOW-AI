import re
import time

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import (
    AssessmentEvidence,
    AssessmentReview,
    Candidate,
    CandidateEvaluation,
    CandidateProfileVersion,
    CriterionAssessment,
    CriterionCategory,
    EvaluationConfiguration,
    EvaluationCriterion,
    EvidenceState,
    Job,
    ResumeStatus,
    ResumeVersion,
)
from backend.app.evaluations.criteria import latest_configuration, tenant_job_or_404
from backend.app.evaluations.retrieval import EvidenceRetriever, RetrievedEvidence
from backend.app.schemas.evaluations import (
    AssessmentEvidenceResponse,
    AssessmentResponse,
    CandidateComparisonResponse,
    ComparisonCandidateCell,
    ComparisonCriterionRow,
    EvaluationResponse,
    EvaluationSummaryResponse,
    ReviewResponse,
)

ENGINE_VERSION = "evidence-evaluator-v1"
YEAR_RANGE = re.compile(r"\b((?:19|20)\d{2})\s*[-–—]\s*((?:19|20)\d{2})\b")


class AssessmentDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: EvidenceState
    score: float | None = Field(default=None, ge=0, le=1)
    uncertainty: float = Field(ge=0, le=1)
    explanation: str = Field(min_length=10, max_length=2_000)
    match_method: str
    semantic_similarity: float | None = Field(default=None, ge=0, le=1)


def _years_from_evidence(evidence: list[RetrievedEvidence]) -> float | None:
    durations = []
    for item in evidence:
        for start, end in YEAR_RANGE.findall(item.span.snippet):
            if int(end) >= int(start):
                durations.append(float(int(end) - int(start)))
    return max(durations) if durations else None


def decide_assessment(
    criterion: EvaluationCriterion, evidence: list[RetrievedEvidence]
) -> AssessmentDecision:
    if any(item.conflicting for item in evidence):
        return AssessmentDecision(
            state=EvidenceState.requires_human_verification,
            score=None,
            uncertainty=0.85,
            explanation=(
                "The resume contains conflicting or explicitly negative evidence for this "
                "criterion. A recruiter must verify the claim."
            ),
            match_method="conflict_guard",
            semantic_similarity=max((item.similarity for item in evidence), default=None),
        )
    positive = [item for item in evidence if not item.conflicting]
    exact_terms = {term.casefold() for item in positive for term in item.exact_terms}
    related_terms = {term.casefold() for item in positive for term in item.related_terms}
    required_terms = {term.casefold() for term in criterion.terms}
    semantic = [item for item in positive if item.match_type == "semantic"]
    max_similarity = max((item.similarity for item in positive), default=None)
    average_source_uncertainty = (
        sum(item.span.uncertainty for item in positive) / len(positive) if positive else 1.0
    )

    if criterion.category == CriterionCategory.skill:
        explicit_skill_exact = {
            term.casefold()
            for item in positive
            if item.span.field_path.startswith("skills.")
            for term in item.exact_terms
        }
        if required_terms and required_terms.issubset(explicit_skill_exact):
            return AssessmentDecision(
                state=EvidenceState.demonstrated,
                score=1.0,
                uncertainty=min(0.25, average_source_uncertainty),
                explanation=(
                    "Every configured skill term is explicitly listed in resume skill "
                    "evidence."
                ),
                match_method="exact_skill",
                semantic_similarity=max_similarity,
            )
        if exact_terms or related_terms:
            return AssessmentDecision(
                state=EvidenceState.partially_demonstrated,
                score=0.5,
                uncertainty=max(0.3, average_source_uncertainty),
                explanation=(
                    "The resume contains explicit contextual or recruiter-configured related skill "
                    "evidence, but does not explicitly demonstrate every configured term."
                ),
                match_method="related_or_contextual_skill",
                semantic_similarity=max_similarity,
            )
    elif exact_terms:
        if criterion.minimum_years is not None:
            years = _years_from_evidence(positive)
            if years is None:
                return AssessmentDecision(
                    state=EvidenceState.requires_human_verification,
                    score=None,
                    uncertainty=0.7,
                    explanation=(
                        "Relevant experience evidence exists, but its duration cannot be verified "
                        "against the configured minimum."
                    ),
                    match_method="duration_ambiguous",
                    semantic_similarity=max_similarity,
                )
            if years < criterion.minimum_years:
                return AssessmentDecision(
                    state=EvidenceState.partially_demonstrated,
                    score=0.5,
                    uncertainty=max(0.25, average_source_uncertainty),
                    explanation=(
                        "Relevant experience is evidenced, but the explicit period "
                        f"({years:g} years) "
                        f"is below the configured {criterion.minimum_years:g}-year threshold."
                    ),
                    match_method="experience_duration_partial",
                    semantic_similarity=max_similarity,
                )
        state = (
            EvidenceState.demonstrated
            if required_terms.issubset(exact_terms)
            else EvidenceState.partially_demonstrated
        )
        return AssessmentDecision(
            state=state,
            score=1.0 if state == EvidenceState.demonstrated else 0.5,
            uncertainty=min(0.35, max(0.1, average_source_uncertainty)),
            explanation=(
                "All configured terms are supported by explicit resume evidence."
                if state == EvidenceState.demonstrated
                else (
                    "Some, but not all, configured terms are supported by explicit "
                    "resume evidence."
                )
            ),
            match_method="exact_context",
            semantic_similarity=max_similarity,
        )
    if related_terms:
        return AssessmentDecision(
            state=EvidenceState.partially_demonstrated,
            score=0.5,
            uncertainty=max(0.4, average_source_uncertainty),
            explanation=(
                "A recruiter-configured related term is evidenced, but the primary requirement is "
                "not explicit."
            ),
            match_method="configured_related_term",
            semantic_similarity=max_similarity,
        )
    if semantic:
        return AssessmentDecision(
            state=EvidenceState.requires_human_verification,
            score=None,
            uncertainty=0.75,
            explanation=(
                "Semantic retrieval found potentially relevant text, but similarity alone cannot "
                "prove that the candidate meets this criterion."
            ),
            match_method="semantic_retrieval_only",
            semantic_similarity=max_similarity,
        )
    return AssessmentDecision(
        state=EvidenceState.not_evidenced,
        score=None,
        uncertainty=1.0,
        explanation=(
            "The submitted resume does not provide evidence for this criterion. This does not mean "
            "the candidate lacks the capability."
        ),
        match_method="no_evidence",
        semantic_similarity=max_similarity,
    )


def run_evaluation(
    db: Session,
    *,
    organization_id: str,
    actor_id: str,
    job_id: str,
    candidate_id: str,
    retriever: EvidenceRetriever | None = None,
) -> CandidateEvaluation:
    started = time.perf_counter()
    job = tenant_job_or_404(db, job_id, organization_id)
    candidate = db.scalar(
        select(Candidate).where(
            Candidate.id == candidate_id, Candidate.organization_id == organization_id
        )
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="Candidate not found")
    configuration = latest_configuration(db, job.id, organization_id)
    if configuration is None or not configuration.criteria:
        raise HTTPException(status_code=409, detail="The job has no evaluation criteria")
    resume = db.scalar(
        select(ResumeVersion)
        .where(
            ResumeVersion.candidate_id == candidate.id,
            ResumeVersion.organization_id == organization_id,
            ResumeVersion.status == ResumeStatus.completed,
        )
        .order_by(ResumeVersion.version_number.desc())
    )
    if resume is None:
        raise HTTPException(status_code=409, detail="The candidate has no completed resume profile")
    profile = db.scalar(
        select(CandidateProfileVersion)
        .where(
            CandidateProfileVersion.resume_version_id == resume.id,
            CandidateProfileVersion.organization_id == organization_id,
        )
        .order_by(CandidateProfileVersion.created_at.desc())
    )
    if profile is None:
        raise HTTPException(status_code=409, detail="The candidate profile is unavailable")
    existing = db.scalar(
        select(CandidateEvaluation).where(
            CandidateEvaluation.candidate_id == candidate.id,
            CandidateEvaluation.job_id == job.id,
            CandidateEvaluation.configuration_id == configuration.id,
            CandidateEvaluation.resume_version_id == resume.id,
            CandidateEvaluation.engine_version == ENGINE_VERSION,
        )
    )
    if existing:
        return existing

    evidence_retriever = retriever or EvidenceRetriever()
    evaluation = CandidateEvaluation(
        organization_id=organization_id,
        job_id=job.id,
        candidate_id=candidate.id,
        configuration_id=configuration.id,
        resume_version_id=resume.id,
        engine_version=ENGINE_VERSION,
        embedding_model=evidence_retriever.embeddings.model_id,
        total_score=None,
        evidence_coverage=0,
        latency_ms=0,
        quality_metrics={},
        created_by=actor_id,
    )
    scored_weight = 0.0
    weighted_score = 0.0
    positive_claims = 0
    supported_claims = 0
    for criterion in configuration.criteria:
        retrieved = evidence_retriever.retrieve(
            db,
            organization_id=organization_id,
            resume_version_id=resume.id,
            category=criterion.category,
            description=criterion.description,
            terms=criterion.terms,
            related_terms=criterion.related_terms,
        )
        decision = AssessmentDecision.model_validate(
            decide_assessment(criterion, retrieved).model_dump()
        )
        assessment = CriterionAssessment(
            organization_id=organization_id,
            criterion_id=criterion.id,
            original_state=decision.state,
            original_score=decision.score,
            uncertainty=decision.uncertainty,
            explanation=decision.explanation,
            match_method=decision.match_method,
            semantic_similarity=decision.semantic_similarity,
        )
        for item in retrieved:
            assessment.evidence.append(
                AssessmentEvidence(
                    organization_id=organization_id,
                    evidence_span_id=item.span.id,
                    resume_version_id=resume.id,
                    field_path=item.span.field_path,
                    page_number=item.span.page_number,
                    snippet=item.span.snippet,
                    start_offset=item.span.start_offset,
                    end_offset=item.span.end_offset,
                    match_type=item.match_type,
                    similarity=item.similarity,
                )
            )
        evaluation.assessments.append(assessment)
        if decision.score is not None:
            scored_weight += criterion.weight
            weighted_score += criterion.weight * decision.score
        if decision.state in {
            EvidenceState.demonstrated,
            EvidenceState.partially_demonstrated,
        }:
            positive_claims += 1
            if retrieved:
                supported_claims += 1
    total_weight = sum(item.weight for item in configuration.criteria)
    evaluation.total_score = (
        round(weighted_score / scored_weight * 100, 2) if scored_weight else None
    )
    evaluation.evidence_coverage = round(scored_weight / total_weight, 4) if total_weight else 0
    evaluation.quality_metrics = {
        "positive_claims": positive_claims,
        "supported_positive_claims": supported_claims,
        "unsupported_claims": positive_claims - supported_claims,
        "evidence_support_rate": (
            round(supported_claims / positive_claims, 4) if positive_claims else None
        ),
    }
    evaluation.latency_ms = round((time.perf_counter() - started) * 1000, 3)
    db.add(evaluation)
    db.commit()
    db.refresh(evaluation)
    return evaluation


def _latest_review(assessment: CriterionAssessment) -> AssessmentReview | None:
    return max(assessment.reviews, key=lambda review: review.created_at, default=None)


def assessment_response(assessment: CriterionAssessment, total_weight: float) -> AssessmentResponse:
    review = _latest_review(assessment)
    effective_state = (
        review.corrected_state if review and review.corrected_state else assessment.original_state
    )
    effective_score = (
        review.corrected_score
        if review and review.corrected_state is not None
        else assessment.original_score
    )
    criterion = assessment.criterion
    return AssessmentResponse(
        id=assessment.id,
        criterion_id=criterion.criterion_key,
        criterion_name=criterion.name,
        criterion_description=criterion.description,
        category=criterion.category,
        weight=criterion.weight,
        normalized_weight=criterion.weight / total_weight * 100,
        is_required=criterion.is_required,
        original_state=assessment.original_state,
        original_score=assessment.original_score,
        effective_state=effective_state,
        effective_score=effective_score,
        uncertainty=assessment.uncertainty,
        explanation=assessment.explanation,
        match_method=assessment.match_method,
        semantic_similarity=assessment.semantic_similarity,
        evidence=[
            AssessmentEvidenceResponse(
                id=item.id,
                resume_version_id=item.resume_version_id,
                field_path=item.field_path,
                page_number=item.page_number,
                snippet=item.snippet,
                start_offset=item.start_offset,
                end_offset=item.end_offset,
                match_type=item.match_type,
                similarity=item.similarity,
            )
            for item in assessment.evidence
        ],
        reviews=[
            ReviewResponse(
                id=item.id,
                reviewer_id=item.reviewer_id,
                corrected_state=item.corrected_state,
                corrected_score=item.corrected_score,
                marked_for_verification=item.marked_for_verification,
                comment=item.comment,
                created_at=item.created_at,
            )
            for item in sorted(assessment.reviews, key=lambda review: review.created_at)
        ],
    )


def evaluation_response(db: Session, evaluation: CandidateEvaluation) -> EvaluationResponse:
    job = db.get(Job, evaluation.job_id)
    candidate = db.get(Candidate, evaluation.candidate_id)
    configuration = db.get(EvaluationConfiguration, evaluation.configuration_id)
    total_weight = sum(item.weight for item in configuration.criteria)
    return EvaluationResponse(
        id=evaluation.id,
        job_id=job.id,
        job_title=job.title,
        candidate_id=candidate.id,
        candidate_name=candidate.display_name,
        criteria_version=configuration.version,
        criteria_checksum=configuration.checksum,
        engine_version=evaluation.engine_version,
        embedding_model=evaluation.embedding_model,
        total_score=evaluation.total_score,
        evidence_coverage=evaluation.evidence_coverage,
        latency_ms=evaluation.latency_ms,
        quality_metrics=evaluation.quality_metrics,
        created_at=evaluation.created_at,
        assessments=[assessment_response(item, total_weight) for item in evaluation.assessments],
    )


def evaluation_summary(db: Session, evaluation: CandidateEvaluation) -> EvaluationSummaryResponse:
    candidate = db.get(Candidate, evaluation.candidate_id)
    configuration = db.get(EvaluationConfiguration, evaluation.configuration_id)
    return EvaluationSummaryResponse(
        id=evaluation.id,
        job_id=evaluation.job_id,
        candidate_id=candidate.id,
        candidate_name=candidate.display_name,
        total_score=evaluation.total_score,
        evidence_coverage=evaluation.evidence_coverage,
        criteria_version=configuration.version,
        created_at=evaluation.created_at,
    )


def compare_candidates(
    db: Session, *, organization_id: str, job_id: str, candidate_ids: list[str]
) -> CandidateComparisonResponse:
    job = tenant_job_or_404(db, job_id, organization_id)
    evaluations: list[CandidateEvaluation] = []
    for candidate_id in candidate_ids:
        evaluation = db.scalar(
            select(CandidateEvaluation)
            .where(
                CandidateEvaluation.organization_id == organization_id,
                CandidateEvaluation.job_id == job_id,
                CandidateEvaluation.candidate_id == candidate_id,
            )
            .order_by(CandidateEvaluation.created_at.desc())
        )
        if evaluation is None:
            raise HTTPException(
                status_code=409,
                detail=f"Candidate {candidate_id} has not been evaluated for this job",
            )
        evaluations.append(evaluation)
    criterion_keys: list[str] = []
    by_evaluation: dict[str, dict[str, CriterionAssessment]] = {}
    for evaluation in evaluations:
        mapping = {item.criterion.criterion_key: item for item in evaluation.assessments}
        by_evaluation[evaluation.id] = mapping
        for key in mapping:
            if key not in criterion_keys:
                criterion_keys.append(key)
    rows = []
    for key in criterion_keys:
        representative = next(mapping[key] for mapping in by_evaluation.values() if key in mapping)
        cells = []
        for evaluation in evaluations:
            assessment = by_evaluation[evaluation.id].get(key)
            if assessment is None:
                continue
            response = assessment_response(
                assessment,
                sum(item.criterion.weight for item in evaluation.assessments),
            )
            candidate = db.get(Candidate, evaluation.candidate_id)
            cells.append(
                ComparisonCandidateCell(
                    candidate_id=candidate.id,
                    candidate_name=candidate.display_name,
                    state=response.effective_state,
                    score=response.effective_score,
                    explanation=response.explanation,
                    evidence=response.evidence,
                )
            )
        rows.append(
            ComparisonCriterionRow(
                criterion_id=key,
                criterion_name=representative.criterion.name,
                weight=representative.criterion.weight,
                candidates=cells,
            )
        )
    return CandidateComparisonResponse(
        job_id=job.id,
        job_title=job.title,
        disclaimer=(
            "This comparison presents evidence differences only. It is not a ranking or hiring "
            "recommendation, and missing evidence is not proof of missing capability."
        ),
        criteria=rows,
    )
