from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.routes.candidates import tenant_candidate_or_404
from backend.app.db.models import (
    CandidateEvaluation,
    EvaluationConfiguration,
    EvaluationCriterion,
    EvidenceState,
    ResumeVersion,
)
from backend.app.evaluations.criteria import tenant_job_or_404
from backend.app.evaluations.retrieval import contains_term
from backend.app.schemas.evaluations import (
    AssessmentEvidenceResponse,
    ReviewResponse,
    SkillGapGroups,
    SkillGapItem,
    SkillGapReportResponse,
    SkillGapSummary,
)

SKILL_GAP_DISCLAIMER = (
    "Not evidenced means the resume did not contain supporting evidence for this requirement; "
    "it does not prove the candidate lacks the skill. Final hiring decisions remain with humans."
)


def _term_coverage(
    criterion: EvaluationCriterion, snippets: list[str]
) -> tuple[list[str], list[str], list[str]]:
    combined = " ".join(snippets)
    matched_terms = [term for term in criterion.terms if contains_term(combined, term)]
    matched_related = [
        term for term in criterion.related_terms if contains_term(combined, term)
    ]
    missing_terms = [term for term in criterion.terms if term not in matched_terms]
    return matched_terms, matched_related, missing_terms


def build_skill_gap_report(
    db: Session,
    *,
    organization_id: str,
    job_id: str,
    candidate_id: str,
) -> SkillGapReportResponse:
    """Build an explainable skill gap report from the latest candidate evaluation."""
    job = tenant_job_or_404(db, job_id, organization_id)
    candidate = tenant_candidate_or_404(candidate_id, organization_id, db)

    evaluation = db.scalar(
        select(CandidateEvaluation)
        .where(
            CandidateEvaluation.organization_id == organization_id,
            CandidateEvaluation.job_id == job.id,
            CandidateEvaluation.candidate_id == candidate.id,
        )
        .order_by(CandidateEvaluation.created_at.desc())
    )
    if evaluation is None:
        raise HTTPException(
            status_code=404,
            detail="No evaluation found for this job and candidate",
        )

    evaluated_config = db.get(EvaluationConfiguration, evaluation.configuration_id)
    latest_config = db.scalar(
        select(EvaluationConfiguration)
        .where(
            EvaluationConfiguration.job_id == job.id,
            EvaluationConfiguration.organization_id == organization_id,
        )
        .order_by(EvaluationConfiguration.version.desc())
    )
    latest_resume = db.scalar(
        select(ResumeVersion)
        .where(
            ResumeVersion.candidate_id == candidate.id,
            ResumeVersion.organization_id == organization_id,
        )
        .order_by(ResumeVersion.version_number.desc())
    )

    stale_reasons: list[str] = []
    if latest_config is not None and evaluated_config is not None:
        if latest_config.version != evaluated_config.version:
            stale_reasons.append(
                f"Criteria updated from v{evaluated_config.version} to v{latest_config.version}."
            )
    if latest_resume is not None and latest_resume.id != evaluation.resume_version_id:
        stale_reasons.append("A newer resume version has been uploaded.")

    criteria_by_id = {
        c.id: c
        for c in (evaluated_config.criteria if evaluated_config is not None else [])
    }
    total_weight = sum(c.weight for c in criteria_by_id.values())
    weights = {
        c.id: (c.weight / total_weight) * 100.0 if total_weight > 0 else 0.0
        for c in criteria_by_id.values()
    }

    grouped: dict[EvidenceState, list[SkillGapItem]] = {
        EvidenceState.demonstrated: [],
        EvidenceState.partially_demonstrated: [],
        EvidenceState.requires_human_verification: [],
        EvidenceState.not_evidenced: [],
    }
    required_gaps = 0

    for assessment in evaluation.assessments:
        criterion = criteria_by_id[assessment.criterion_id]
        eff_state = assessment.original_state
        for rev in assessment.reviews:
            if rev.corrected_state is not None:
                eff_state = rev.corrected_state
        snippets = [ev.snippet for ev in assessment.evidence]
        matched_terms, matched_related, missing_terms = _term_coverage(criterion, snippets)

        if criterion.is_required and eff_state != EvidenceState.demonstrated:
            required_gaps += 1

        item = SkillGapItem(
            assessment_id=assessment.id,
            criterion_id=criterion.id,
            criterion_name=criterion.name,
            criterion_description=criterion.description,
            category=criterion.category,
            weight=criterion.weight,
            normalized_weight=weights.get(criterion.id, 0.0),
            is_required=criterion.is_required,
            original_state=assessment.original_state,
            effective_state=eff_state,
            uncertainty=assessment.uncertainty,
            semantic_similarity=assessment.semantic_similarity,
            match_method=assessment.match_method,
            explanation=assessment.explanation,
            matched_terms=matched_terms,
            matched_related_terms=matched_related,
            missing_terms=missing_terms,
            evidence=[
                AssessmentEvidenceResponse.model_validate(ev, from_attributes=True)
                for ev in assessment.evidence
            ],
            reviews=[
                ReviewResponse.model_validate(rev, from_attributes=True)
                for rev in assessment.reviews
            ],
        )
        grouped[eff_state].append(item)

    return SkillGapReportResponse(
        evaluation_id=evaluation.id,
        job_id=job.id,
        job_title=job.title,
        candidate_id=candidate.id,
        candidate_name=candidate.display_name,
        criteria_version=evaluated_config.version if evaluated_config else 0,
        latest_criteria_version=latest_config.version if latest_config else 0,
        resume_version_id=evaluation.resume_version_id,
        engine_version=evaluation.engine_version,
        embedding_model=evaluation.embedding_model,
        is_stale=bool(stale_reasons),
        stale_reason=" ".join(stale_reasons) if stale_reasons else None,
        disclaimer=SKILL_GAP_DISCLAIMER,
        summary=SkillGapSummary(
            demonstrated=len(grouped[EvidenceState.demonstrated]),
            partially_demonstrated=len(grouped[EvidenceState.partially_demonstrated]),
            requires_human_verification=len(
                grouped[EvidenceState.requires_human_verification]
            ),
            not_evidenced=len(grouped[EvidenceState.not_evidenced]),
            required_gaps_count=required_gaps,
            total_requirements=len(evaluation.assessments),
        ),
        groups=SkillGapGroups(
            demonstrated=grouped[EvidenceState.demonstrated],
            partially_demonstrated=grouped[EvidenceState.partially_demonstrated],
            requires_human_verification=grouped[
                EvidenceState.requires_human_verification
            ],
            not_evidenced=grouped[EvidenceState.not_evidenced],
        ),
        created_at=evaluation.created_at,
    )
