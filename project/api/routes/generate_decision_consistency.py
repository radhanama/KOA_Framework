from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_decision_consistency_service
from app.features.generate_decision_consistency.schemas import (
    GenerateDecisionConsistencyJobResponse,
    GenerateDecisionConsistencyRequest,
)
from app.features.generate_decision_consistency.service import GenerateDecisionConsistencyService


router = APIRouter(
    prefix="/api/generate_decision_consistency",
    tags=["generate_decision_consistency"],
)


@router.post("/jobs", response_model=GenerateDecisionConsistencyJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_decision_consistency(
    payload: GenerateDecisionConsistencyRequest,
    service: GenerateDecisionConsistencyService = Depends(get_generate_decision_consistency_service),
) -> GenerateDecisionConsistencyJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateDecisionConsistencyJobResponse)
def get_generate_decision_consistency_job(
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
