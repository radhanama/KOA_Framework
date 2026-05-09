from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import (
    get_epistemic_clarification_cycle_job,
    get_epistemic_clarification_cycle_service,
)
from app.features.epistemic_clarification_cycle.schemas import (
    ClarificationCycleJobResponse,
    ClarificationCycleRequest,
)
from app.features.epistemic_clarification_cycle.service import EpistemicClarificationCycleService
from app.workflows.jobs.epistemic_clarification_cycle_job import EpistemicClarificationCycleJob


router = APIRouter(prefix="/api/epistemic_clarification_cycle", tags=["epistemic_clarification_cycle"])


@router.post("/jobs", response_model=ClarificationCycleJobResponse, status_code=status.HTTP_201_CREATED)
def start_epistemic_clarification_cycle(
    payload: ClarificationCycleRequest,
    job: EpistemicClarificationCycleJob = Depends(get_epistemic_clarification_cycle_job),
) -> ClarificationCycleJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=ClarificationCycleJobResponse)
def get_epistemic_clarification_cycle_job_route(
    job_id: str,
    service: EpistemicClarificationCycleService = Depends(get_epistemic_clarification_cycle_service),
) -> ClarificationCycleJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Clarification cycle job '{job_id}' was not found.",
        )
    return job
