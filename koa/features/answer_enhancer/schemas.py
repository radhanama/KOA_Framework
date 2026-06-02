from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from koa.core.models.common import ProviderName


EnhancementStyle = Literal["short", "detailed", "executive", "technical"]


class EnrichedAnswerArtifact(BaseModel):
    answer_id: str
    style: EnhancementStyle
    enhanced_answer: str
    evidence_explanation: str
    suggested_next_questions: list[str] = Field(default_factory=list)
    artifact_summary: str | None = None


class AnswerEnhancementResult(BaseModel):
    applied: bool
    available: bool
    provider: ProviderName | None = None
    model: str | None = None
    style: EnhancementStyle
    artifact_path: str | None = None
    notes: list[str] = Field(default_factory=list)
    answers: list[EnrichedAnswerArtifact] = Field(default_factory=list)


class AnswerEnhancerArtifact(BaseModel):
    job_id: str
    created_at: datetime
    answers_job_id: str
    provider: ProviderName | None = None
    model: str | None = None
    style: EnhancementStyle
    applied: bool
    available: bool
    notes: list[str] = Field(default_factory=list)
    answers: list[EnrichedAnswerArtifact] = Field(default_factory=list)
