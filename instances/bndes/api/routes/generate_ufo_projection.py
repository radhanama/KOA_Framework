from fastapi import APIRouter, HTTPException, status

from koa.features.generate_ufo_projection import service as generate_ufo_projection_service
from koa.features.generate_ufo_projection.schemas import GenerateUfoProjectionJobResponse


router = APIRouter(prefix="/api/generate_ufo_projection", tags=["generate_ufo_projection"])


@router.get("/jobs/{job_id}", response_model=GenerateUfoProjectionJobResponse)
def get_generate_ufo_projection_job_route(job_id: str) -> GenerateUfoProjectionJobResponse:
    result = generate_ufo_projection_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"UFO projection job '{job_id}' was not found.",
        )
    return result
