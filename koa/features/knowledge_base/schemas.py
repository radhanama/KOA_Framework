from datetime import datetime

from pydantic import BaseModel, Field


class KnowledgeBaseManifest(BaseModel):
    knowledge_base_id: str
    created_at: datetime
    onboarding_job_id: str
    semantic_bridge_job_id: str
    semantic_requirements_job_id: str
    contract_count: int
    criterion_count: int
    evidence_count: int
    adapter_ids: list[str] = Field(default_factory=list)
    artifact_directory: str
    knowledge_base_path: str


class KnowledgeBaseContract(BaseModel):
    contract_id: str
    source_path: str
    source_name: str
    file_type: str
    clause_count: int
    text_length: int
    matched_criteria: list[str] = Field(default_factory=list)


class KnowledgeBaseCriterion(BaseModel):
    criterion_id: str
    label: str
    question_id: str
    intent: str
    target_concepts: list[str] = Field(default_factory=list)
    target_entity_ids: list[str] = Field(default_factory=list)
    target_relation_ids: list[str] = Field(default_factory=list)
    required_condition_ids: list[str] = Field(default_factory=list)
    topic_tags: list[str] = Field(default_factory=list)
    action_tags: list[str] = Field(default_factory=list)
    aliases: list[str] = Field(default_factory=list)
    evidence_count: int = 0
    contract_ids: list[str] = Field(default_factory=list)


class KnowledgeBaseEvidence(BaseModel):
    evidence_id: str
    criterion_id: str
    contract_id: str
    clause_id: str
    clause_title: str
    source_path: str
    source_name: str
    evidence_excerpt: str
    matched_terms: list[str] = Field(default_factory=list)
    matched_score: float = 0.0
    match_profile: str = "heuristic"


class KnowledgeBaseDocument(BaseModel):
    manifest: KnowledgeBaseManifest
    contracts: list[KnowledgeBaseContract] = Field(default_factory=list)
    criteria: list[KnowledgeBaseCriterion] = Field(default_factory=list)
    evidences: list[KnowledgeBaseEvidence] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
