from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_extract_semantic_requirements_job
from app.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse
from app.workflows.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob


router = APIRouter(
    prefix="/api/extract_semantic_requirements",
    tags=["extract_semantic_requirements"],
)


@router.get("/jobs/{job_id}", response_model=SemanticRequirementsJobResponse)
def get_extraction_job(
    job_id: str,
    job: ExtractSemanticRequirementsJob = Depends(get_extract_semantic_requirements_job),
) -> SemanticRequirementsJobResponse:
    result = job.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic requirements job '{job_id}' was not found.",
        )
    return result
