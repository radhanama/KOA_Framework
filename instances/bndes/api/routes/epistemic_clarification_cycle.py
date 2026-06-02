from fastapi import APIRouter, HTTPException, status

from koa.features.epistemic_clarification_cycle import service as epistemic_clarification_cycle_service
from koa.features.epistemic_clarification_cycle.schemas import ClarificationCycleJobResponse


router = APIRouter(prefix="/api/epistemic_clarification_cycle", tags=["epistemic_clarification_cycle"])


@router.get("/jobs/{job_id}", response_model=ClarificationCycleJobResponse)
def get_epistemic_clarification_cycle_job_route(job_id: str) -> ClarificationCycleJobResponse:
    job = epistemic_clarification_cycle_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Clarification cycle job '{job_id}' was not found.",
        )
    return job
