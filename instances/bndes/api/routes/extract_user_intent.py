from fastapi import APIRouter, HTTPException, status

from koa.features.extract_user_intent import service as extract_user_intent_service
from koa.features.extract_user_intent.schemas import GenerateUserIntentJobResponse


router = APIRouter(prefix="/api/extract_user_intent", tags=["extract_user_intent"])


@router.get("/jobs/{job_id}", response_model=GenerateUserIntentJobResponse)
def get_extract_user_intent_job_route(job_id: str) -> GenerateUserIntentJobResponse:
    job = extract_user_intent_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User intent job '{job_id}' was not found.",
        )
    return job
