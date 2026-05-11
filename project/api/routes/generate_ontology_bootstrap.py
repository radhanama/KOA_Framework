from fastapi import APIRouter, HTTPException, status

from app.features.generate_ontology_bootstrap import service as generate_ontology_bootstrap_service
from app.features.generate_ontology_bootstrap.schemas import GenerateOntologyBootstrapJobResponse


router = APIRouter(prefix="/api/generate_ontology_bootstrap", tags=["generate_ontology_bootstrap"])


@router.get("/jobs/{job_id}", response_model=GenerateOntologyBootstrapJobResponse)
def get_generate_ontology_bootstrap_job_route(job_id: str) -> GenerateOntologyBootstrapJobResponse:
    result = generate_ontology_bootstrap_service.get_job(job_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ontology bootstrap job '{job_id}' was not found.",
        )
    return result
