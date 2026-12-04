from fastapi import APIRouter

from backend.app.api.routes import (
    auth,
    candidates,
    criteria,
    evaluation_lab,
    evaluations,
    execution_audit,
    interviews,
    invitations,
    jobs,
    scheduling,
    skill_gaps,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(jobs.router)
api_router.include_router(candidates.router)
api_router.include_router(criteria.router)
api_router.include_router(evaluations.router)
api_router.include_router(evaluation_lab.router)
api_router.include_router(execution_audit.router)
api_router.include_router(skill_gaps.router)
api_router.include_router(interviews.router)
api_router.include_router(invitations.recruiter_router)
api_router.include_router(invitations.candidate_router)
api_router.include_router(scheduling.recruiter_router)
api_router.include_router(scheduling.candidate_router)
