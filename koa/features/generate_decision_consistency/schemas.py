from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from koa.features.extract_user_intent.schemas import UserIntentArtifact
from koa.features.generate_decision_explanations.schemas import DecisionItemExplanationArtifact
from koa.features.generate_decision_list.schemas import DecisionAlternativeArtifact


JobStatus = Literal["pending", "completed", "failed"]
ConsistencyVerdict = Literal["consistent", "partially_consistent", "open_with_gaps", "inconsistent"]


class DecisionItemConsistencyArtifact(BaseModel):
    decision_item_id: str
    decision_label: str
    consistency_score: float
    consistency_verdict: ConsistencyVerdict
    checks_passed: list[str] = Field(default_factory=list)
    checks_failed: list[str] = Field(default_factory=list)
    unresolved_gap_ids: list[str] = Field(default_factory=list)
    contradictory_criterion_ids: list[str] = Field(default_factory=list)
    explanation_present: bool = False


class GenerateDecisionConsistencyRequest(BaseModel):
    user_intent_job_id: str
    decision_list_job_id: str
    decision_explanations_job_id: str
    semantic_ground_job_id: str


class GenerateDecisionConsistencyJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    user_intent_job_id: str
    decision_list_job_id: str
    decision_explanations_job_id: str
    semantic_ground_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    decision_consistency_path: str
    koa_result_path: str
    consistency_status: ConsistencyVerdict
    recommended_decision_item_id: str | None = None
    user_intent: UserIntentArtifact
    decision_list: list[DecisionAlternativeArtifact] = Field(default_factory=list)
    item_explanations: list[DecisionItemExplanationArtifact] = Field(default_factory=list)
    item_consistency: list[DecisionItemConsistencyArtifact] = Field(default_factory=list)
    koa_result_summary: str
    notes: list[str] = Field(default_factory=list)
