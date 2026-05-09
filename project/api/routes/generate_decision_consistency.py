from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_decision_consistency_service
from app.features.generate_decision_consistency.schemas import GenerateDecisionConsistencyJobResponse
from app.features.generate_decision_consistency.service import GenerateDecisionConsistencyService


router = APIRouter(
    prefix="/api/generate_decision_consistency",
    tags=["generate_decision_consistency"],
)


@router.get("/jobs/{job_id}", response_model=GenerateDecisionConsistencyJobResponse)
def get_generate_decision_consistency_job_route(
    job_id: str,
    service: GenerateDecisionConsistencyService = Depends(get_generate_decision_consistency_service),
) -> GenerateDecisionConsistencyJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision consistency job '{job_id}' was not found.",
        )
    return job
