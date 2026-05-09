from fastapi import APIRouter, Depends, HTTPException, status

from app.features.analyze_data_sources.schemas import (
    GenerateDataSourceAnalysisJobResponse,
    GenerateDataSourceAnalysisRequest,
)
from app.features.analyze_data_sources.service import AnalyzeDataSourcesService
from app.workflows.jobs.analyze_data_sources_job import AnalyzeDataSourcesJob
from project.api.dependencies import (
    get_analyze_data_sources_job,
    get_analyze_data_sources_service,
)


router = APIRouter(prefix="/api/analyze_data_sources", tags=["analyze_data_sources"])


@router.post("/jobs", response_model=GenerateDataSourceAnalysisJobResponse, status_code=status.HTTP_201_CREATED)
def start_analyze_data_sources(
    payload: GenerateDataSourceAnalysisRequest,
    job: AnalyzeDataSourcesJob = Depends(get_analyze_data_sources_job),
) -> GenerateDataSourceAnalysisJobResponse:
    try:
        return job.start_job(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/jobs/{job_id}", response_model=GenerateDataSourceAnalysisJobResponse)
def get_analyze_data_sources_job_route(
    job_id: str,
    service: AnalyzeDataSourcesService = Depends(get_analyze_data_sources_service),
) -> GenerateDataSourceAnalysisJobResponse:
    job = service.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Data source analysis job '{job_id}' was not found.",
        )
    return job
