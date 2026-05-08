from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_knowledge_base_service
from app.features.generate_knowledge_base.schemas import (
    GenerateKnowledgeBaseJobResponse,
    GenerateKnowledgeBaseRequest,
)
from app.features.generate_knowledge_base.service import GenerateKnowledgeBaseService


router = APIRouter(prefix="/api/generate_knowledge_base", tags=["generate_knowledge_base"])


@router.post("/jobs", response_model=GenerateKnowledgeBaseJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_knowledge_base(
    payload: GenerateKnowledgeBaseRequest,
    service: GenerateKnowledgeBaseService = Depends(get_generate_knowledge_base_service),
) -> GenerateKnowledgeBaseJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateKnowledgeBaseJobResponse)
def get_generate_knowledge_base_job(
    job_id: str,
    service: GenerateKnowledgeBaseService = Depends(get_generate_knowledge_base_service),
) -> GenerateKnowledgeBaseJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge base job '{job_id}' was not found.",
        )
    return job
