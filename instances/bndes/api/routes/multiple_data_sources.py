from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from project.api.dependencies import get_multiple_data_sources_service
from koa.features.multiple_data_sources.schemas import (
    RegisterSourceRequest,
    RegisterSourceResponse,
    SelectSourceRequest,
    SelectSourceResponse,
    SourceFileItem,
    SourceRecord,
)
from koa.features.multiple_data_sources.service import MultipleDataSourcesService


router = APIRouter(prefix="/api/multiple_data_sources", tags=["multiple_data_sources"])


@router.get("/sources", response_model=list[SourceRecord])
def list_sources(
    service: MultipleDataSourcesService = Depends(get_multiple_data_sources_service),
) -> list[SourceRecord]:
    return service.list_sources()


@router.post("/sources/register", response_model=RegisterSourceResponse, status_code=status.HTTP_201_CREATED)
def register_source(
    payload: RegisterSourceRequest,
    service: MultipleDataSourcesService = Depends(get_multiple_data_sources_service),
) -> RegisterSourceResponse:
    return RegisterSourceResponse(source=service.register_source(payload))


@router.get("/sources/{source_id}/files", response_model=list[SourceFileItem])
def list_source_files(
    source_id: str,
    service: MultipleDataSourcesService = Depends(get_multiple_data_sources_service),
) -> list[SourceFileItem]:
    try:
        return service.list_source_files(source_id)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error


@router.post("/sources/select", response_model=SelectSourceResponse)
def select_source(
    payload: SelectSourceRequest,
    service: MultipleDataSourcesService = Depends(get_multiple_data_sources_service),
) -> SelectSourceResponse:
    try:
        source = service.select_source(payload)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error)) from error
    return SelectSourceResponse(source=source)


@router.post("/sources/upload", response_model=RegisterSourceResponse, status_code=status.HTTP_201_CREATED)
async def upload_source_files(
    files: list[UploadFile] = File(...),
    name: str | None = Form(default=None),
    service: MultipleDataSourcesService = Depends(get_multiple_data_sources_service),
) -> RegisterSourceResponse:
    try:
        source = await service.upload_files(files=files, name=name)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error
    return RegisterSourceResponse(source=source)
