from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_decision_explanations_service
from app.features.generate_decision_explanations.schemas import GenerateDecisionExplanationsJobResponse
from app.features.generate_decision_explanations.service import GenerateDecisionExplanationsService


router = APIRouter(
    prefix="/api/generate_decision_explanations",
    tags=["generate_decision_explanations"],
)


@router.get("/jobs/{job_id}", response_model=GenerateDecisionExplanationsJobResponse)
def get_generate_decision_explanations_job_route(
    job_id: str,
    service: GenerateDecisionExplanationsService = Depends(get_generate_decision_explanations_service),
) -> GenerateDecisionExplanationsJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision explanations job '{job_id}' was not found.",
        )
    return job
