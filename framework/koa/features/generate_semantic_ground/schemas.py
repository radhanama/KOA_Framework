from datetime import datetime
from typing import Any
from typing import Literal

from pydantic import BaseModel, Field

from app.features.domain_policy.schemas import DomainPolicySnapshot


JobStatus = Literal["pending", "completed", "failed"]


class SemanticGroundLink(BaseModel):
    link_id: str
    criterion_id: str
    question_id: str
    concept_ids: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    support_type: str
    satisfied_condition_ids: list[str] = Field(default_factory=list)
    missing_condition_ids: list[str] = Field(default_factory=list)
    contradictory_condition_ids: list[str] = Field(default_factory=list)
    grounding_verdict: str = "ungrounded"
    closure_status: Literal["closed", "open_gap", "closed_with_commitment"] = "open_gap"
    gap_ids: list[str] = Field(default_factory=list)
    policy_item_keys: list[str] = Field(default_factory=list)


class SemanticGroundConditionAssessment(BaseModel):
    condition_id: str
    criterion_id: str
    predicate: str
    expected_value: str
    status: str
    assessment_basis: str = "heuristic_match"
    matched_evidence_ids: list[str] = Field(default_factory=list)
    matched_terms: list[str] = Field(default_factory=list)
    explanation: str
    policy_item_key: str | None = None


class SemanticGroundGap(BaseModel):
    gap_id: str
    criterion_id: str
    gap_type: Literal[
        "threshold_gap",
        "equivalence_gap",
        "conflict_gap",
        "evidence_gap",
        "formalization_gap",
    ]
    severity: Literal["low", "medium", "high"]
    description: str
    why_it_blocks_closure: str
    needs_user_input: bool = True
    policy_key: str | None = None
    suggested_question: str | None = None
    suggested_options: list[str] = Field(default_factory=list)
    recommended_option: str | None = None
    expected_after_state: str | None = None
    affected_stages: list[str] = Field(default_factory=list)


class SemanticGroundAmbiguity(BaseModel):
    ambiguity_id: str
    category: str
    question: str
    why_ambiguous: str
    options: list[str] = Field(default_factory=list)
    recommended_option: str | None = None
    needs_user_input: bool = False
    source_stage: str = "semantic_unpacking"


class GenerateSemanticGroundRequest(BaseModel):
    session_id: str | None = None
    semantic_requirements_job_id: str
    semantic_bridge_job_id: str
    knowledge_base_id: str
    ontology_bootstrap_job_id: str
    ufo_projection_job_id: str


class GenerateSemanticGroundJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str | None = None
    semantic_requirements_job_id: str
    semantic_bridge_job_id: str
    knowledge_base_id: str
    ontology_bootstrap_job_id: str
    ufo_projection_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    semantic_ground_path: str
    semantic_ground_prolog_path: str
    semantic_ground_report_path: str
    link_count: int
    links: list[SemanticGroundLink] = Field(default_factory=list)
    condition_assessments: list[SemanticGroundConditionAssessment] = Field(default_factory=list)
    gaps: list[SemanticGroundGap] = Field(default_factory=list)
    ambiguities: list[SemanticGroundAmbiguity] = Field(default_factory=list)
    policy_snapshot: DomainPolicySnapshot | None = None
    closure_status: Literal["closed", "open_gap", "closed_with_commitment"] = "open_gap"
    semantic_ground_report: dict[str, Any] = Field(default_factory=dict)
    semantic_ground_prolog_content: str = ""
    notes: list[str] = Field(default_factory=list)
