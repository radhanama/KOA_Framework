from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]
DecisionLevel = Literal["critical", "high", "medium", "low", "insufficient"]
DecisionStatus = Literal["recommended", "alternative", "rejected", "insufficient"]


class DecisionAlternativeArtifact(BaseModel):
    decision_item_id: str
    decision_label: str
    decision_level: DecisionLevel
    rank: int
    support_score: float
    decision_status: DecisionStatus
    summary: str
    supporting_answer_ids: list[str] = Field(default_factory=list)
    supporting_criterion_ids: list[str] = Field(default_factory=list)
    supporting_link_ids: list[str] = Field(default_factory=list)
    supporting_signals: list[str] = Field(default_factory=list)
    missing_signals: list[str] = Field(default_factory=list)
    contradictory_signals: list[str] = Field(default_factory=list)
    open_gap_ids: list[str] = Field(default_factory=list)


class GenerateDecisionListRequest(BaseModel):
    session_id: str
    user_intent_job_id: str
    decision_logic_job_id: str
    data_source_analysis_job_id: str
    semantic_ground_job_id: str
    answers_job_id: str


class GenerateDecisionListJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str
    user_intent_job_id: str
    decision_logic_job_id: str
    data_source_analysis_job_id: str
    semantic_ground_job_id: str
    answers_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    decision_list_path: str
    ordered_decision_list_path: str
    item_count: int
    recommended_decision_item_id: str | None = None
    decision_list: list[DecisionAlternativeArtifact] = Field(default_factory=list)
    ordered_decision_item_ids: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
