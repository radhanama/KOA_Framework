from fastapi import APIRouter, HTTPException, status

from koa.features.generate_semantic_bridge import service as generate_semantic_bridge_service
from koa.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse


router = APIRouter(
    prefix="/api/generate_semantic_bridge",
    tags=["generate_semantic_bridge"],
)


@router.get("/jobs/{job_id}", response_model=SemanticBridgeJobResponse)
def get_semantic_bridge_job(job_id: str) -> SemanticBridgeJobResponse:
    result = generate_semantic_bridge_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic bridge job '{job_id}' was not found.",
        )
    return result
