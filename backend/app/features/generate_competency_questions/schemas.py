from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


JobStatus = Literal["pending", "completed", "failed"]


class CompetencyQuestionArtifact(BaseModel):
    question_id: str
    question: str
    intent: str
    criterion_id: str
    source_question_id: str | None = None
    target_concepts: list[str] = Field(default_factory=list)
    target_entity_ids: list[str] = Field(default_factory=list)
    target_relation_ids: list[str] = Field(default_factory=list)
    required_condition_ids: list[str] = Field(default_factory=list)
    contracts_covered: list[str] = Field(default_factory=list)
    evidence_count: int = 0
    source_artifacts: list[str] = Field(default_factory=list)


class GenerateCompetencyQuestionsRequest(BaseModel):
    knowledge_base_id: str


class GenerateCompetencyQuestionsJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    knowledge_base_id: str
    onboarding_job_id: str
    semantic_requirements_job_id: str
    semantic_bridge_job_id: str
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    competency_questions_path: str
    question_count: int
    questions: list[CompetencyQuestionArtifact] = Field(default_factory=list)
    generic_notes: list[str] = Field(default_factory=list)
    bndes_specific_notes: list[str] = Field(default_factory=list)
    heuristic_notes: list[str] = Field(default_factory=list)
