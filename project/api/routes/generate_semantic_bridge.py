from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_semantic_bridge_service
from app.features.generate_semantic_bridge.schemas import (
    SemanticBridgeJobResponse,
    SemanticBridgeRequest,
)
from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService


router = APIRouter(
    prefix="/api/generate_semantic_bridge",
    tags=["generate_semantic_bridge"],
)


@router.post("/jobs", response_model=SemanticBridgeJobResponse, status_code=status.HTTP_201_CREATED)
def start_semantic_bridge(
    payload: SemanticBridgeRequest,
    service: GenerateSemanticBridgeService = Depends(get_generate_semantic_bridge_service),
) -> SemanticBridgeJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=SemanticBridgeJobResponse)
def get_semantic_bridge_job(
    job_id: str,
    service: GenerateSemanticBridgeService = Depends(get_generate_semantic_bridge_service),
) -> SemanticBridgeJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic bridge job '{job_id}' was not found.",
        )
    return job
