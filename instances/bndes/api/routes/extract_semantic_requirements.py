from fastapi import APIRouter, HTTPException, status

from koa.features.extract_semantic_requirements import service as extract_semantic_requirements_service
from koa.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse


router = APIRouter(
    prefix="/api/extract_semantic_requirements",
    tags=["extract_semantic_requirements"],
)


@router.get("/jobs/{job_id}", response_model=SemanticRequirementsJobResponse)
def get_extraction_job(job_id: str) -> SemanticRequirementsJobResponse:
    result = extract_semantic_requirements_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic requirements job '{job_id}' was not found.",
        )
    return result
