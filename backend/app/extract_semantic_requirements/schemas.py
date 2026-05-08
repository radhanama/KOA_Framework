from datetime import datetime
from typing import Any
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class SemanticRequirementConcept(BaseModel):
    concept_id: str
    label: str
    description: str
    source: str
    confidence: float = 1.0


class SemanticNeedEntity(BaseModel):
    entity_id: str
    label: str
    entity_type: str
    source: str
    confidence: float = 1.0
    qualifiers: list[str] = Field(default_factory=list)
    mentions: list[str] = Field(default_factory=list)


class SemanticNeedRelation(BaseModel):
    relation_id: str
    relation_type: str
    source_entity_id: str
    target_entity_id: str
    source: str
    confidence: float = 1.0
    rationale: str | None = None


class SemanticNeedCondition(BaseModel):
    condition_id: str
    label: str
    condition_kind: str
    subject_entity_ids: list[str] = Field(default_factory=list)
    predicate: str
    expected_value: str
    source: str
    truth_requirement: str
    evidence_requirement: str
    confidence: float = 1.0
    related_concept_ids: list[str] = Field(default_factory=list)


class SemanticNeedAmbiguity(BaseModel):
    ambiguity_id: str
    category: str
    question: str
    why_ambiguous: str
    options: list[str] = Field(default_factory=list)
    recommended_option: str | None = None
    needs_user_input: bool = False


class SemanticRequirementQuestion(BaseModel):
    question_id: str
    question: str
    intent: str
    source: str
    target_concepts: list[str] = Field(default_factory=list)
    target_entity_ids: list[str] = Field(default_factory=list)
    target_relation_ids: list[str] = Field(default_factory=list)
    target_condition_ids: list[str] = Field(default_factory=list)


class SemanticRequirementsRequest(BaseModel):
    session_id: str
    onboarding_job_id: str
    base_ontology_id: str | None = None
    ontology_bootstrap_job_id: str | None = None
    ufo_projection_job_id: str | None = None


class SemanticRequirementsJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str
    onboarding_job_id: str
    base_ontology_id: str | None = None
    ontology_bootstrap_job_id: str | None = None
    ufo_projection_job_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    semantic_requirements_path: str
    concept_count: int
    question_count: int
    concepts: list[SemanticRequirementConcept] = Field(default_factory=list)
    entities: list[SemanticNeedEntity] = Field(default_factory=list)
    relations: list[SemanticNeedRelation] = Field(default_factory=list)
    conditions: list[SemanticNeedCondition] = Field(default_factory=list)
    ambiguities: list[SemanticNeedAmbiguity] = Field(default_factory=list)
    question_frames: list[SemanticRequirementQuestion] = Field(default_factory=list)
    generic_notes: list[str] = Field(default_factory=list)
    bndes_specific_notes: list[str] = Field(default_factory=list)
    heuristic_notes: list[str] = Field(default_factory=list)
    formal_context_summary: dict[str, Any] = Field(default_factory=dict)
