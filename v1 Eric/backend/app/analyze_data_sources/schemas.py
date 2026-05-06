from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]
RequirementCategory = Literal["required", "missing", "complementary"]
RequirementStatus = Literal["available", "missing", "recommended"]


class AvailableDataSourceArtifact(BaseModel):
    source_key: str
    label: str
    source_type: str
    availability_status: Literal["available", "partial"] = "available"
    path: str | None = None
    file_paths: list[str] = Field(default_factory=list)
    coverage_tags: list[str] = Field(default_factory=list)
    rationale: str


class DataSourceRequirementArtifact(BaseModel):
    requirement_id: str
    label: str
    category: RequirementCategory
    status: RequirementStatus
    coverage_tags: list[str] = Field(default_factory=list)
    satisfied_by_source_keys: list[str] = Field(default_factory=list)
    rationale: str
    suggested_examples: list[str] = Field(default_factory=list)


class GenerateDataSourceAnalysisRequest(BaseModel):
    session_id: str
    source_id: str
    user_intent_job_id: str
    decision_logic_job_id: str
    base_ontology_id: str | None = None


class GenerateDataSourceAnalysisJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str
    source_id: str
    user_intent_job_id: str
    decision_logic_job_id: str
    base_ontology_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    data_source_analysis_path: str
    available_count: int
    required_count: int
    missing_count: int
    complementary_count: int
    available_data_sources: list[AvailableDataSourceArtifact] = Field(default_factory=list)
    required_data_sources: list[DataSourceRequirementArtifact] = Field(default_factory=list)
    missing_data_sources: list[DataSourceRequirementArtifact] = Field(default_factory=list)
    complementary_data_sources: list[DataSourceRequirementArtifact] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
