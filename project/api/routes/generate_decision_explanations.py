from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import (
    get_generate_decision_explanations_job,
    get_generate_decision_explanations_service,
)
from app.features.generate_decision_explanations.schemas import (
    GenerateDecisionExplanationsJobResponse,
    GenerateDecisionExplanationsRequest,
)
from app.features.generate_decision_explanations.service import GenerateDecisionExplanationsService
from app.workflows.jobs.generate_decision_explanations_job import GenerateDecisionExplanationsJob


router = APIRouter(
    prefix="/api/generate_decision_explanations",
    tags=["generate_decision_explanations"],
)


@router.post("/jobs", response_model=GenerateDecisionExplanationsJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_decision_explanations(
    payload: GenerateDecisionExplanationsRequest,
    job: GenerateDecisionExplanationsJob = Depends(get_generate_decision_explanations_job),
) -> GenerateDecisionExplanationsJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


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
