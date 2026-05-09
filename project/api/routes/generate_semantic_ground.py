from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_semantic_ground_job
from app.features.generate_semantic_ground.schemas import (
    GenerateSemanticGroundJobResponse,
    GenerateSemanticGroundRequest,
)
from app.workflows.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob


router = APIRouter(prefix="/api/generate_semantic_ground", tags=["generate_semantic_ground"])


@router.post("/jobs", response_model=GenerateSemanticGroundJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_semantic_ground(
    payload: GenerateSemanticGroundRequest,
    job: GenerateSemanticGroundJob = Depends(get_generate_semantic_ground_job),
) -> GenerateSemanticGroundJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateSemanticGroundJobResponse)
def get_generate_semantic_ground_job_route(
    job_id: str,
    job: GenerateSemanticGroundJob = Depends(get_generate_semantic_ground_job),
) -> GenerateSemanticGroundJobResponse:
    result = job.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Semantic ground job '{job_id}' was not found.",
        )
    return result
