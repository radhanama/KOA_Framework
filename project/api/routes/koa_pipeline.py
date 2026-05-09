from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from project.api.dependencies import get_koa_full_pipeline_service
from app.workflows.orchestration.koa_full_pipeline import (
    KoaFullPipelineService,
    KoaRunRequest,
    KoaRunStateResponse,
)


router = APIRouter(prefix="/api/koa", tags=["koa-pipeline"])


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
