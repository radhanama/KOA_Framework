from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_knowledge_base_job
from app.features.generate_knowledge_base.schemas import (
    GenerateKnowledgeBaseJobResponse,
    GenerateKnowledgeBaseRequest,
)
from app.workflows.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob


router = APIRouter(prefix="/api/generate_knowledge_base", tags=["generate_knowledge_base"])


@router.post("/jobs", response_model=GenerateKnowledgeBaseJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_knowledge_base(
    payload: GenerateKnowledgeBaseRequest,
    job: GenerateKnowledgeBaseJob = Depends(get_generate_knowledge_base_job),
) -> GenerateKnowledgeBaseJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateKnowledgeBaseJobResponse)
def get_generate_knowledge_base_job_route(
    job_id: str,
    job: GenerateKnowledgeBaseJob = Depends(get_generate_knowledge_base_job),
) -> GenerateKnowledgeBaseJobResponse:
    result = job.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge base job '{job_id}' was not found.",
        )
    return result
