from fastapi import APIRouter, HTTPException, status

from koa.features.generate_semantic_ground import service as generate_semantic_ground_service
from koa.features.generate_semantic_ground.schemas import GenerateSemanticGroundJobResponse


router = APIRouter(prefix="/api/generate_semantic_ground", tags=["generate_semantic_ground"])


@router.get("/jobs/{job_id}", response_model=GenerateSemanticGroundJobResponse)
def get_generate_semantic_ground_job_route(job_id: str) -> GenerateSemanticGroundJobResponse:
    result = generate_semantic_ground_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic ground job '{job_id}' was not found.",
        )
    return result
