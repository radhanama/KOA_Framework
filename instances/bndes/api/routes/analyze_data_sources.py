from fastapi import APIRouter, HTTPException, status

from app.features.analyze_data_sources import service as analyze_data_sources_service
from app.features.analyze_data_sources.schemas import GenerateDataSourceAnalysisJobResponse


router = APIRouter(prefix="/api/analyze_data_sources", tags=["analyze_data_sources"])


@router.get("/jobs/{job_id}", response_model=GenerateDataSourceAnalysisJobResponse)
def get_analyze_data_sources_job_route(job_id: str) -> GenerateDataSourceAnalysisJobResponse:
    job = analyze_data_sources_service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source analysis job '{job_id}' was not found.",
        )
    return job
