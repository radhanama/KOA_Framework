from datetime import datetime
from typing import Any
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class UfoProjectionEntity(BaseModel):
    entity_id: str
    entity_type: str
    source_contract_id: str
    source_clause_id: str | None = None
    attributes: dict[str, str | int | list[str]] = Field(default_factory=dict)


class UfoProjectionRelation(BaseModel):
    relation_id: str
    relation_type: str
    source_entity_id: str
    target_entity_id: str
    source_contract_id: str
    source_clause_id: str | None = None
    rationale: str | None = None


class GenerateUfoProjectionRequest(BaseModel):
    onboarding_job_id: str
    ontology_bootstrap_job_id: str
    base_ontology_id: str = "ufo_service_contract_v2"


class GenerateUfoProjectionJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    onboarding_job_id: str
    ontology_bootstrap_job_id: str
    base_ontology_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    ufo_projection_path: str
    ufo_projection_prolog_path: str
    mapping_report_path: str
    entity_count: int
    entities: list[UfoProjectionEntity] = Field(default_factory=list)
    relations: list[UfoProjectionRelation] = Field(default_factory=list)
    mapping_report: dict[str, Any] = Field(default_factory=dict)
    ufo_projection_prolog_content: str = ""
    notes: list[str] = Field(default_factory=list)
