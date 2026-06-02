from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable
from uuid import uuid4


@runtime_checkable
class UploadFile(Protocol):
    filename: str | None

    async def read(self) -> bytes: ...

from koa.core.io_utils import ensure_directory
from koa.core.paths import ARTIFACTS_DIR
from koa.features.multiple_data_sources.data_source_adapters.directory_source import DirectorySourceAdapter
from koa.features.multiple_data_sources.schemas import (
    RegisterSourceRequest,
    SelectSourceRequest,
    SourceFileItem,
    SourceRecord,
)
from koa.features.multiple_data_sources.source_registry import SourceRegistry


class MultipleDataSourcesService:
    def __init__(self, registry: SourceRegistry) -> None:
        self.registry = registry
        self.directory_adapter = DirectorySourceAdapter()

    def list_sources(self) -> list[SourceRecord]:
        return self.registry.list_sources()

    def get_source(self, source_id: str) -> SourceRecord | None:
        return self.registry.get(source_id)

    def register_source(self, payload: RegisterSourceRequest) -> SourceRecord:
        return self.registry.upsert(name=payload.name.strip(), path=payload.path.strip())

    def list_source_files(self, source_id: str) -> list[SourceFileItem]:
        source = self.registry.get(source_id)
        if source is None:
            raise ValueError(f"Source '{source_id}' was not found.")
        return self.directory_adapter.list_files(Path(source.path))

    def select_source(self, payload: SelectSourceRequest) -> SourceRecord:
        return self.registry.select(
            source_id=payload.source_id,
            selected_file_paths=payload.selected_file_paths,
        )

    async def upload_files(self, files: list[UploadFile], name: str | None = None) -> SourceRecord:
        if not files:
            raise ValueError("No files were provided for upload.")

        upload_dir = ensure_directory(ARTIFACTS_DIR / "uploaded_sources" / str(uuid4()))
        saved_paths: list[str] = []
        for file in files:
            suffix = Path(file.filename or "").suffix.lower()
            if suffix not in {".txt", ".pdf"}:
                raise ValueError(f"Unsupported uploaded file '{file.filename}'.")
            destination = upload_dir / (file.filename or f"uploaded{suffix}")
            content = await file.read()
            destination.write_bytes(content)
            saved_paths.append(str(destination))

        source = self.registry.upsert(
            name=(name or "User-uploaded files").strip(),
            path=str(upload_dir),
        )
        return self.registry.select(source.source_id, saved_paths)
