from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]
UserInformationKind = Literal["goal", "context", "constraint", "question_context", "policy_hint"]


class UserInformationItemArtifact(BaseModel):
    item_id: str
    content: str
    kind: UserInformationKind = "context"
    source: str = "user_information_needs"


class UserIntentArtifact(BaseModel):
    intent_id: str
    session_id: str
    case_name: str | None = None
    user_need: str
    user_informations: list[UserInformationItemArtifact] = Field(default_factory=list)
    decision_policies: list[str] = Field(default_factory=list)
    explicit_questions: list[str] = Field(default_factory=list)
    focus_concept_ids: list[str] = Field(default_factory=list)
    decision_dimensions: list[str] = Field(default_factory=list)
    primary_decision_goal: str
    decision_scope: str
    decision_subject: str
    requested_outputs: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    success_criteria: list[str] = Field(default_factory=list)
    summary: str


class GenerateUserIntentRequest(BaseModel):
    session_id: str
    source_id: str | None = None
    base_ontology_id: str | None = None


class GenerateUserIntentJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str
    source_id: str | None = None
    base_ontology_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    user_intent_path: str
    information_count: int
    question_count: int
    focus_count: int
    user_intent: UserIntentArtifact
    notes: list[str] = Field(default_factory=list)
