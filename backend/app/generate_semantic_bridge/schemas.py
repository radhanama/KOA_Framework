from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class SemanticBridgeCriterion(BaseModel):
    criterion_id: str
    label: str
    question_id: str
    intent: str
    target_concepts: list[str] = Field(default_factory=list)
    target_entity_ids: list[str] = Field(default_factory=list)
    target_relation_ids: list[str] = Field(default_factory=list)
    required_condition_ids: list[str] = Field(default_factory=list)
    evaluation_mode: str = "all_required"


class SemanticBridgeSignature(BaseModel):
    criterion_id: str
    topic_tags: list[str] = Field(default_factory=list)
    action_tags: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    normalized_concepts: list[str] = Field(default_factory=list)


class SemanticBridgeMapping(BaseModel):
    mapping_id: str
    question_id: str
    source_fragment: str
    mapped_entity_ids: list[str] = Field(default_factory=list)
    mapped_relation_ids: list[str] = Field(default_factory=list)
    mapped_condition_ids: list[str] = Field(default_factory=list)
    unresolved_gaps: list[str] = Field(default_factory=list)
    rationale: str


class SemanticBridgeCondition(BaseModel):
    condition_id: str
    criterion_id: str
    label: str
    predicate: str
    expected_value: str
    evaluation_rule: str
    evidence_terms: list[str] = Field(default_factory=list)


class SemanticBridgeRequest(BaseModel):
    semantic_requirements_job_id: str


class SemanticBridgeJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    semantic_requirements_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    semantic_bridge_path: str
    criterion_count: int
    signature_count: int
    criteria: list[SemanticBridgeCriterion] = Field(default_factory=list)
    signatures: list[SemanticBridgeSignature] = Field(default_factory=list)
    mappings: list[SemanticBridgeMapping] = Field(default_factory=list)
    conditions: list[SemanticBridgeCondition] = Field(default_factory=list)
    generic_notes: list[str] = Field(default_factory=list)
    bndes_specific_notes: list[str] = Field(default_factory=list)
    heuristic_notes: list[str] = Field(default_factory=list)
