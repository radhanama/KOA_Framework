from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class DecisionLogicConceptArtifact(BaseModel):
    concept_id: str
    label: str
    description: str
    source: str
    confidence: float = 1.0


class DecisionLogicEntityArtifact(BaseModel):
    entity_id: str
    label: str
    entity_type: str
    source: str
    mentions: list[str] = Field(default_factory=list)
    linked_concept_ids: list[str] = Field(default_factory=list)


class DecisionLogicRelationArtifact(BaseModel):
    relation_id: str
    relation_type: str
    source_entity_id: str
    target_entity_id: str
    rationale: str


class DecisionLogicConstraintArtifact(BaseModel):
    constraint_id: str
    label: str
    predicate: str
    expected_value: str
    truth_requirement: str
    evidence_requirement: str
    linked_concept_ids: list[str] = Field(default_factory=list)


class DecisionCriterionArtifact(BaseModel):
    criterion_id: str
    label: str
    question: str
    linked_concept_ids: list[str] = Field(default_factory=list)
    linked_constraint_ids: list[str] = Field(default_factory=list)
    decision_role: str = "decision_question"


class DecisionRuleArtifact(BaseModel):
    rule_id: str
    label: str
    rule_type: str
    if_all_of: list[str] = Field(default_factory=list)
    if_any_of: list[str] = Field(default_factory=list)
    then_outcome: str
    rationale: str


class GenerateDecisionLogicRequest(BaseModel):
    session_id: str
    user_intent_job_id: str
    base_ontology_id: str | None = None


class GenerateDecisionLogicJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str
    user_intent_job_id: str
    base_ontology_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    decision_logic_path: str
    concept_count: int
    criterion_count: int
    rule_count: int
    decision_logic_summary: str
    concepts: list[DecisionLogicConceptArtifact] = Field(default_factory=list)
    entities: list[DecisionLogicEntityArtifact] = Field(default_factory=list)
    relations: list[DecisionLogicRelationArtifact] = Field(default_factory=list)
    constraints: list[DecisionLogicConstraintArtifact] = Field(default_factory=list)
    decision_criteria: list[DecisionCriterionArtifact] = Field(default_factory=list)
    decision_rules: list[DecisionRuleArtifact] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
