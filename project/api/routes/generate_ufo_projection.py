from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_ufo_projection_service
from app.features.generate_ufo_projection.schemas import (
    GenerateUfoProjectionJobResponse,
    GenerateUfoProjectionRequest,
)
from app.features.generate_ufo_projection.service import GenerateUfoProjectionService


router = APIRouter(prefix="/api/generate_ufo_projection", tags=["generate_ufo_projection"])


@router.post("/jobs", response_model=GenerateUfoProjectionJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_ufo_projection(
    payload: GenerateUfoProjectionRequest,
    service: GenerateUfoProjectionService = Depends(get_generate_ufo_projection_service),
) -> GenerateUfoProjectionJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateUfoProjectionJobResponse)
def get_generate_ufo_projection_job(
    job_id: str,
    service: GenerateUfoProjectionService = Depends(get_generate_ufo_projection_service),
) -> GenerateUfoProjectionJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"UFO projection job '{job_id}' was not found.",
        )
    return job
