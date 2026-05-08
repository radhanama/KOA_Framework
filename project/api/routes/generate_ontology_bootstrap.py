from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_generate_ontology_bootstrap_service
from app.features.generate_ontology_bootstrap.schemas import (
    GenerateOntologyBootstrapJobResponse,
    GenerateOntologyBootstrapRequest,
)
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService


router = APIRouter(prefix="/api/generate_ontology_bootstrap", tags=["generate_ontology_bootstrap"])


@router.post("/jobs", response_model=GenerateOntologyBootstrapJobResponse, status_code=status.HTTP_201_CREATED)
def start_generate_ontology_bootstrap(
    payload: GenerateOntologyBootstrapRequest,
    service: GenerateOntologyBootstrapService = Depends(get_generate_ontology_bootstrap_service),
) -> GenerateOntologyBootstrapJobResponse:
    try:
        return service.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateOntologyBootstrapJobResponse)
def get_generate_ontology_bootstrap_job(
    job_id: str,
    service: GenerateOntologyBootstrapService = Depends(get_generate_ontology_bootstrap_service),
) -> GenerateOntologyBootstrapJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ontology bootstrap job '{job_id}' was not found.",
        )
    return job
