from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_knowledge_base_service
from app.features.knowledge_base.schemas import KnowledgeBaseDocument
from app.features.knowledge_base.service import KnowledgeBaseService


router = APIRouter(prefix="/api/knowledge_base", tags=["knowledge_base"])


@router.get("/{knowledge_base_id}", response_model=KnowledgeBaseDocument)
def get_knowledge_base(
    knowledge_base_id: str,
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> KnowledgeBaseDocument:
    document = service.get_knowledge_base(knowledge_base_id)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge base '{knowledge_base_id}' was not found.",
        )
    return document
