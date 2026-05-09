from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_decision_logic_service
from app.features.generate_decision_logic.schemas import GenerateDecisionLogicJobResponse
from app.features.generate_decision_logic.service import GenerateDecisionLogicService


router = APIRouter(prefix="/api/generate_decision_logic", tags=["generate_decision_logic"])


@router.get("/jobs/{job_id}", response_model=GenerateDecisionLogicJobResponse)
def get_generate_decision_logic_job_route(
    job_id: str,
    service: GenerateDecisionLogicService = Depends(get_generate_decision_logic_service),
) -> GenerateDecisionLogicJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision logic job '{job_id}' was not found.",
        )
    return job
