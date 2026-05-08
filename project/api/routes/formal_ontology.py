from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_formal_ontology_service
from app.features.formal_ontology.schemas import BaseOntologyDocument, FormalOntologyListResponse
from app.features.formal_ontology.service import FormalOntologyService


router = APIRouter(prefix="/api/formal_ontology", tags=["formal_ontology"])


@router.get("/base", response_model=FormalOntologyListResponse)
def list_base_ontologies(
    service: FormalOntologyService = Depends(get_formal_ontology_service),
) -> FormalOntologyListResponse:
    return service.list_base_ontologies()


@router.get("/base/{ontology_id}", response_model=BaseOntologyDocument)
def get_base_ontology(
    ontology_id: str,
    service: FormalOntologyService = Depends(get_formal_ontology_service),
) -> BaseOntologyDocument:
    ontology = service.get_base_ontology(ontology_id)
    if ontology is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Base ontology '{ontology_id}' was not found.",
        )
    return ontology
