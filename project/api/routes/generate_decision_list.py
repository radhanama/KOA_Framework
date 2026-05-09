from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_decision_list_service
from app.features.generate_decision_list.schemas import GenerateDecisionListJobResponse
from app.features.generate_decision_list.service import GenerateDecisionListService


router = APIRouter(prefix="/api/generate_decision_list", tags=["generate_decision_list"])


@router.get("/jobs/{job_id}", response_model=GenerateDecisionListJobResponse)
def get_generate_decision_list_job_route(
    job_id: str,
    service: GenerateDecisionListService = Depends(get_generate_decision_list_service),
) -> GenerateDecisionListJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision list job '{job_id}' was not found.",
        )
    return job
