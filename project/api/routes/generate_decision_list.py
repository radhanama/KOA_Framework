from fastapi import APIRouter, HTTPException, status

from app.features.generate_decision_list import service as generate_decision_list_service
from app.features.generate_decision_list.schemas import GenerateDecisionListJobResponse


router = APIRouter(prefix="/api/generate_decision_list", tags=["generate_decision_list"])


@router.get("/jobs/{job_id}", response_model=GenerateDecisionListJobResponse)
def get_generate_decision_list_job_route(job_id: str) -> GenerateDecisionListJobResponse:
    job = generate_decision_list_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision list job '{job_id}' was not found.",
        )
    return job
