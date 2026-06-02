from fastapi import APIRouter, HTTPException, status

from koa.features.generate_decision_explanations import service as generate_decision_explanations_service
from koa.features.generate_decision_explanations.schemas import GenerateDecisionExplanationsJobResponse


router = APIRouter(
    prefix="/api/generate_decision_explanations",
    tags=["generate_decision_explanations"],
)


@router.get("/jobs/{job_id}", response_model=GenerateDecisionExplanationsJobResponse)
def get_generate_decision_explanations_job_route(job_id: str) -> GenerateDecisionExplanationsJobResponse:
    job = generate_decision_explanations_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision explanations job '{job_id}' was not found.",
        )
    return job
