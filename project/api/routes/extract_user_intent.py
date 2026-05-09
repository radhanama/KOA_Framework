from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_extract_user_intent_service
from app.features.extract_user_intent.schemas import GenerateUserIntentJobResponse
from app.features.extract_user_intent.service import ExtractUserIntentService


router = APIRouter(prefix="/api/extract_user_intent", tags=["extract_user_intent"])


@router.get("/jobs/{job_id}", response_model=GenerateUserIntentJobResponse)
def get_extract_user_intent_job_route(
    job_id: str,
    service: ExtractUserIntentService = Depends(get_extract_user_intent_service),
) -> GenerateUserIntentJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User intent job '{job_id}' was not found.",
        )
    return job
