from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from project.api.dependencies import get_koa_full_pipeline_service
from app.core.artifact_store import get_artifact_store
from app.workflows.orchestration.koa_full_pipeline import (
    KoaFullPipelineService,
    KoaRunRequest,
    KoaRunStateResponse,
)
from app.workflows.pipeline import JobMetadata


router = APIRouter(prefix="/api/koa", tags=["koa-pipeline"])


class PipelineScheduleResponse(BaseModel):
    """Ordered job metadata for a pipeline (live or snapshotted for a run).

    The frontend reads this to render the stepper, eyebrow, labels, and to
    decide which renderer (``view_kind``) handles each stage. Treat as the
    single source of truth for stage order and display.
    """

    pipeline_name: str
    jobs: list[JobMetadata] = Field(default_factory=list)


@router.get("/pipelines/{pipeline_name}/schedule", response_model=PipelineScheduleResponse)
def get_pipeline_schedule(
    pipeline_name: str,
    service: KoaFullPipelineService = Depends(get_koa_full_pipeline_service),
) -> PipelineScheduleResponse:
    """Live schedule for a named pipeline. Today only ``koa`` is exposed."""
    if pipeline_name != service.pipeline.PIPELINE_NAME:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Pipeline '{pipeline_name}' is not registered.",
        )
    return PipelineScheduleResponse(
        pipeline_name=service.pipeline.PIPELINE_NAME,
        jobs=service.pipeline.schedule(),
    )


@router.post("/runs", response_model=KoaRunStateResponse, status_code=status.HTTP_201_CREATED)
def start_koa_run(
    payload: KoaRunRequest,
    service: KoaFullPipelineService = Depends(get_koa_full_pipeline_service),
) -> KoaRunStateResponse:
    try:
        return service.start(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error


@router.get("/runs/{run_id}", response_model=KoaRunStateResponse)
def get_koa_run(
    run_id: str,
    service: KoaFullPipelineService = Depends(get_koa_full_pipeline_service),
) -> KoaRunStateResponse:
    state = service.get_run(run_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KOA run '{run_id}' was not found.",
        )
    return state


@router.get("/runs/{run_id}/schedule", response_model=PipelineScheduleResponse)
def get_koa_run_schedule(
    run_id: str,
    service: KoaFullPipelineService = Depends(get_koa_full_pipeline_service),
) -> PipelineScheduleResponse:
    """Schedule snapshotted for this run.

    Falls back to the live schedule if the run is in memory only and the
    Postgres snapshot is unavailable.
    """
    state = service.get_run(run_id)
    if state is not None and state.pipeline_schedule:
        return PipelineScheduleResponse(
            pipeline_name=state.pipeline_name,
            jobs=list(state.pipeline_schedule),
        )

    persisted = get_artifact_store().load(run_id, "__pipeline_schedule__")
    if persisted is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No schedule recorded for run '{run_id}'.",
        )
    return PipelineScheduleResponse(
        pipeline_name=str(persisted.get("pipeline_name") or "koa"),
        jobs=[JobMetadata.model_validate(item) for item in persisted.get("jobs", [])],
    )


@router.post("/runs/{run_id}/resume", response_model=KoaRunStateResponse)
def resume_koa_run(
    run_id: str,
    service: KoaFullPipelineService = Depends(get_koa_full_pipeline_service),
) -> KoaRunStateResponse:
    state = service.resume(run_id)
    if state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KOA run '{run_id}' was not found.",
        )
    return state
