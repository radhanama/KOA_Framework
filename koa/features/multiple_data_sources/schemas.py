from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


SourceKind = Literal["directory"]
SupportedFileType = Literal["txt", "pdf"]


class SourceFileItem(BaseModel):
    file_id: str
    name: str
    path: str
    extension: SupportedFileType
    size_bytes: int


class SourceRecord(BaseModel):
    source_id: str
    name: str
    path: str
    source_kind: SourceKind = "directory"
    supported_extensions: list[SupportedFileType] = Field(
        default_factory=lambda: ["txt", "pdf"]
    )
    is_selected: bool = False
    selected_file_paths: list[str] = Field(default_factory=list)
    exists: bool
    created_at: datetime


class RegisterSourceRequest(BaseModel):
    name: str
    path: str
    source_kind: SourceKind = "directory"


class SelectSourceRequest(BaseModel):
    source_id: str
    selected_file_paths: list[str] = Field(default_factory=list)


class RegisterSourceResponse(BaseModel):
    source: SourceRecord


class SelectSourceResponse(BaseModel):
    source: SourceRecord
