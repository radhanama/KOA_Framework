from datetime import datetime
from typing import Any
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]
SelectionStrategy = Literal["coverage_and_diversity", "largest_contracts"]


class GoldContractCandidate(BaseModel):
    contract_id: str
    score: float
    reasons: list[str] = Field(default_factory=list)


class OntologyBootstrapSummary(BaseModel):
    bootstrap_id: str
    base_ontology_id: str
    selected_gold_contract_ids: list[str] = Field(default_factory=list)
    allowed_metadata_keys: list[str] = Field(default_factory=list)
    allowed_fact_types: list[str] = Field(default_factory=list)
    canonical_entity_labels: list[str] = Field(default_factory=list)
    canonical_relation_types: list[str] = Field(default_factory=list)
    canonical_condition_predicates: list[str] = Field(default_factory=list)


class GenerateOntologyBootstrapRequest(BaseModel):
    onboarding_job_id: str
    base_ontology_id: str = "ufo_service_contract_v2"
    selection_strategy: SelectionStrategy = "coverage_and_diversity"
    max_gold_contracts: int = 3


class GenerateOntologyBootstrapJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    onboarding_job_id: str
    base_ontology_id: str
    selected_gold_contract_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    ontology_bootstrap_path: str
    ontology_bootstrap_prolog_path: str
    selection_report_path: str
    selection_strategy: SelectionStrategy
    base_ontology_name: str
    candidates: list[GoldContractCandidate] = Field(default_factory=list)
    frozen_tbox_predicates: list[str] = Field(default_factory=list)
    ontology_bootstrap_payload: dict[str, Any] = Field(default_factory=dict)
    ontology_bootstrap_prolog_content: str = ""
    summary: OntologyBootstrapSummary
    notes: list[str] = Field(default_factory=list)
