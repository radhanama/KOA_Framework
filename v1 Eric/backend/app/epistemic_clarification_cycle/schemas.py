from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class ClarificationPrompt(BaseModel):
    prompt_id: str
    category: str
    question: str
    why_ambiguous: str
    options: list[str] = Field(default_factory=list)
    recommended_option: str | None = None
    source_stage: str
    policy_key: str | None = None
    formal_rule: str | None = None
    affected_stages: list[str] = Field(default_factory=list)
    expected_after_state: str | None = None
    status: Literal["open", "resolved", "suppressed"] = "open"
    resolved_by_commitment_id: str | None = None
    resolution_source: str | None = None
    resolution_summary: str | None = None


class ClarificationCycleRequest(BaseModel):
    session_id: str
    semantic_requirements_job_id: str
    semantic_ground_job_id: str


class ClarificationCycleJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    session_id: str
    semantic_requirements_job_id: str
    semantic_ground_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    clarification_cycle_path: str
    prompt_count: int
    resolved_prompt_count: int
    prompts: list[ClarificationPrompt] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
