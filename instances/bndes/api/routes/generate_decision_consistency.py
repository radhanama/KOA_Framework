from fastapi import APIRouter, HTTPException, status

from app.features.generate_decision_consistency import service as generate_decision_consistency_service
from app.features.generate_decision_consistency.schemas import GenerateDecisionConsistencyJobResponse


router = APIRouter(
    prefix="/api/generate_decision_consistency",
    tags=["generate_decision_consistency"],
)


@router.get("/jobs/{job_id}", response_model=GenerateDecisionConsistencyJobResponse)
def get_generate_decision_consistency_job_route(job_id: str) -> GenerateDecisionConsistencyJobResponse:
    job = generate_decision_consistency_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Decision consistency job '{job_id}' was not found.",
        )
    return job
