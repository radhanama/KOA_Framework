from fastapi import APIRouter, HTTPException, status

from koa.features.generate_knowledge_base import service as generate_knowledge_base_service
from koa.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse


router = APIRouter(prefix="/api/generate_knowledge_base", tags=["generate_knowledge_base"])


@router.get("/jobs/{job_id}", response_model=GenerateKnowledgeBaseJobResponse)
def get_generate_knowledge_base_job_route(job_id: str) -> GenerateKnowledgeBaseJobResponse:
    result = generate_knowledge_base_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge base job '{job_id}' was not found.",
        )
    return result
