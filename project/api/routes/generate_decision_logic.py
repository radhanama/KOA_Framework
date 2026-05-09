from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import (
    get_generate_decision_logic_job,
    get_generate_decision_logic_service,
)
from app.features.generate_decision_logic.schemas import (
    GenerateDecisionLogicJobResponse,
    GenerateDecisionLogicRequest,
)
from app.features.generate_decision_logic.service import GenerateDecisionLogicService
from app.workflows.jobs.generate_decision_logic_job import GenerateDecisionLogicJob


router = APIRouter(prefix="/api/generate_decision_logic", tags=["generate_decision_logic"])


@router.post("/jobs", response_model=GenerateDecisionLogicJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_decision_logic(
    payload: GenerateDecisionLogicRequest,
    job: GenerateDecisionLogicJob = Depends(get_generate_decision_logic_job),
) -> GenerateDecisionLogicJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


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
