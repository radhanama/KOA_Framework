from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_extract_semantic_requirements_service
from app.features.extract_semantic_requirements.schemas import (
    SemanticRequirementsJobResponse,
    SemanticRequirementsRequest,
)
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService


router = APIRouter(
    prefix="/api/extract_semantic_requirements",
    tags=["extract_semantic_requirements"],
)


@router.post("/jobs", response_model=SemanticRequirementsJobResponse, status_code=status.HTTP_201_CREATED)
def start_extraction(
    payload: SemanticRequirementsRequest,
    service: ExtractSemanticRequirementsService = Depends(get_extract_semantic_requirements_service),
) -> SemanticRequirementsJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=SemanticRequirementsJobResponse)
def get_extraction_job(
    job_id: str,
    service: ExtractSemanticRequirementsService = Depends(get_extract_semantic_requirements_service),
) -> SemanticRequirementsJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic requirements job '{job_id}' was not found.",
        )
    return job
