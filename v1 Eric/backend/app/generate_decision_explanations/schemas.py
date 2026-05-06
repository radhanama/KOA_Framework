from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class DecisionExplanationEvidenceArtifact(BaseModel):
    evidence_id: str
    contract_id: str
    clause_title: str
    evidence_excerpt: str


class DecisionItemExplanationArtifact(BaseModel):
    decision_item_id: str
    decision_label: str
    short_explanation: str
    technical_explanation: str
    supporting_answer_ids: list[str] = Field(default_factory=list)
    supporting_criterion_ids: list[str] = Field(default_factory=list)
    supporting_evidences: list[DecisionExplanationEvidenceArtifact] = Field(default_factory=list)
    why_not_higher: list[str] = Field(default_factory=list)
    why_not_lower: list[str] = Field(default_factory=list)
    cross_artifact_trace: list[str] = Field(default_factory=list)


class GenerateDecisionExplanationsRequest(BaseModel):
    decision_list_job_id: str
    answers_job_id: str
    semantic_ground_job_id: str


class GenerateDecisionExplanationsJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    decision_list_job_id: str
    answers_job_id: str
    semantic_ground_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    decision_explanations_path: str
    explanation_count: int
    explanations: list[DecisionItemExplanationArtifact] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
