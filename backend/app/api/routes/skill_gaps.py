from fastapi import APIRouter, Query

from backend.app.api.deps import CurrentPrincipal, DbSession
from backend.app.evaluations.skill_gaps import build_skill_gap_report
from backend.app.schemas.evaluations import SkillGapReportResponse

router = APIRouter(prefix="/skill-gaps", tags=["skill-gaps"])


@router.get("", response_model=SkillGapReportResponse)
def get_skill_gaps(
    principal: CurrentPrincipal,
    db: DbSession,
    job_id: str = Query(..., min_length=1),
    candidate_id: str = Query(..., min_length=1),
) -> SkillGapReportResponse:
    return build_skill_gap_report(
        db,
        organization_id=principal.organization_id,
        job_id=job_id,
        candidate_id=candidate_id,
    )
