from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from koa.features.knowledge_base.schemas import (
    KnowledgeBaseContract,
    KnowledgeBaseCriterion,
    KnowledgeBaseEvidence,
    KnowledgeBaseManifest,
)


JobStatus = Literal["pending", "completed", "failed"]


class GenerateKnowledgeBaseRequest(BaseModel):
    onboarding_job_id: str
    semantic_bridge_job_id: str


class GenerateKnowledgeBaseJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    onboarding_job_id: str
    semantic_bridge_job_id: str
    semantic_requirements_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    knowledge_base_id: str
    knowledge_base_path: str
    contract_count: int
    criterion_count: int
    evidence_count: int
    manifest: KnowledgeBaseManifest
    contracts: list[KnowledgeBaseContract] = Field(default_factory=list)
    criteria: list[KnowledgeBaseCriterion] = Field(default_factory=list)
    evidences: list[KnowledgeBaseEvidence] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
