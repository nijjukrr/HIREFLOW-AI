from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from backend.app.api.deps import CurrentPrincipal, DbSession, Principal, require_roles
from backend.app.db.models import (
    AssessmentReview,
    CandidateEvaluation,
    CriterionAssessment,
    EvidenceState,
    Role,
)
from backend.app.evaluations.engine import (
    compare_candidates,
    evaluation_response,
    evaluation_summary,
    run_evaluation,
)
from backend.app.schemas.evaluations import (
    CandidateComparisonRequest,
    CandidateComparisonResponse,
    EvaluationRequest,
    EvaluationResponse,
    EvaluationSummaryResponse,
    ReviewCreate,
    ReviewResponse,
)

router = APIRouter(prefix="/evaluations", tags=["evaluations"])
EvaluationEditor = Annotated[
    Principal, Depends(require_roles(Role.owner, Role.admin, Role.recruiter))
]


def tenant_evaluation_or_404(
    db: DbSession, evaluation_id: str, organization_id: str
) -> CandidateEvaluation:
    evaluation = db.scalar(
        select(CandidateEvaluation).where(
            CandidateEvaluation.id == evaluation_id,
            CandidateEvaluation.organization_id == organization_id,
        )
    )
    if evaluation is None:
        raise HTTPException(status_code=404, detail="Evaluation not found")
    return evaluation


@router.post("", response_model=EvaluationResponse, status_code=status.HTTP_201_CREATED)
def create_evaluation(
    payload: EvaluationRequest, principal: EvaluationEditor, db: DbSession
) -> EvaluationResponse:
    evaluation = run_evaluation(
        db,
        organization_id=principal.organization_id,
        actor_id=principal.user.id,
        job_id=payload.job_id,
        candidate_id=payload.candidate_id,
    )
    return evaluation_response(db, evaluation)


@router.get("", response_model=list[EvaluationSummaryResponse])
def list_evaluations(
    principal: CurrentPrincipal,
    db: DbSession,
    job_id: str | None = None,
    candidate_id: str | None = None,
) -> list[EvaluationSummaryResponse]:
    statement = select(CandidateEvaluation).where(
        CandidateEvaluation.organization_id == principal.organization_id
    )
    if job_id:
        statement = statement.where(CandidateEvaluation.job_id == job_id)
    if candidate_id:
        statement = statement.where(CandidateEvaluation.candidate_id == candidate_id)
    evaluations = list(db.scalars(statement.order_by(CandidateEvaluation.created_at.desc())))
    return [evaluation_summary(db, item) for item in evaluations]


@router.post("/compare", response_model=CandidateComparisonResponse)
def comparison(
    payload: CandidateComparisonRequest, principal: CurrentPrincipal, db: DbSession
) -> CandidateComparisonResponse:
    return compare_candidates(
        db,
        organization_id=principal.organization_id,
        job_id=payload.job_id,
        candidate_ids=payload.candidate_ids,
    )


@router.get("/{evaluation_id}", response_model=EvaluationResponse)
def get_evaluation(
    evaluation_id: str, principal: CurrentPrincipal, db: DbSession
) -> EvaluationResponse:
    return evaluation_response(
        db, tenant_evaluation_or_404(db, evaluation_id, principal.organization_id)
    )


@router.post(
    "/{evaluation_id}/assessments/{assessment_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def review_assessment(
    evaluation_id: str,
    assessment_id: str,
    payload: ReviewCreate,
    principal: CurrentPrincipal,
    db: DbSession,
) -> ReviewResponse:
    evaluation = tenant_evaluation_or_404(db, evaluation_id, principal.organization_id)
    assessment = db.scalar(
        select(CriterionAssessment).where(
            CriterionAssessment.id == assessment_id,
            CriterionAssessment.evaluation_id == evaluation.id,
            CriterionAssessment.organization_id == principal.organization_id,
        )
    )
    if assessment is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    score = payload.corrected_score
    if payload.corrected_state == EvidenceState.demonstrated and score is None:
        score = 1.0
    elif payload.corrected_state == EvidenceState.partially_demonstrated and score is None:
        score = 0.5
    review = AssessmentReview(
        organization_id=principal.organization_id,
        assessment_id=assessment.id,
        reviewer_id=principal.user.id,
        corrected_state=payload.corrected_state,
        corrected_score=score,
        marked_for_verification=payload.marked_for_verification,
        comment=payload.comment,
    )
    db.add(review)
    db.commit()
    db.refresh(review)
    return ReviewResponse(
        id=review.id,
        reviewer_id=review.reviewer_id,
        corrected_state=review.corrected_state,
        corrected_score=review.corrected_score,
        marked_for_verification=review.marked_for_verification,
        comment=review.comment,
        created_at=review.created_at,
    )
