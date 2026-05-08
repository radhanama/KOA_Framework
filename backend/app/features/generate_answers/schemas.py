from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.features.answer_enhancer.schemas import EnrichedAnswerArtifact, EnhancementStyle


JobStatus = Literal["pending", "completed", "failed"]
AnswerStatus = Literal["supported", "partial", "insufficient"]
AlignmentStatus = Literal["direct", "related", "background"]


class AnswerEvidenceArtifact(BaseModel):
    evidence_id: str
    contract_id: str
    clause_id: str
    clause_title: str
    source_path: str
    source_name: str
    evidence_excerpt: str


class GeneratedAnswerArtifact(BaseModel):
    answer_id: str
    question_id: str
    question: str
    criterion_id: str
    answer_status: AnswerStatus
    user_need_alignment: AlignmentStatus
    answer_summary: str
    rationale: str
    contracts_considered: list[str] = Field(default_factory=list)
    artifacts_used: list[str] = Field(default_factory=list)
    formal_artifacts_used: list[str] = Field(default_factory=list)
    formal_grounding_links: list[str] = Field(default_factory=list)
    formal_rationale: str | None = None
    evidences: list[AnswerEvidenceArtifact] = Field(default_factory=list)
    enriched_answer: EnrichedAnswerArtifact | None = None


class GenerateAnswersRequest(BaseModel):
    knowledge_base_id: str
    competency_questions_job_id: str
    session_id: str
    ontology_bootstrap_job_id: str | None = None
    ufo_projection_job_id: str | None = None
    semantic_ground_job_id: str | None = None
    use_llm_enhancer: bool = False
    enhancement_style: EnhancementStyle = "detailed"


class GenerateAnswersJobResponse(BaseModel):
    job_id: str
    status: JobStatus
    knowledge_base_id: str
    competency_questions_job_id: str
    session_id: str
    onboarding_job_id: str
    semantic_requirements_job_id: str
    semantic_bridge_job_id: str
    ontology_bootstrap_job_id: str | None = None
    ufo_projection_job_id: str | None = None
    semantic_ground_job_id: str | None = None
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    answers_path: str
    enhancement_artifact_path: str | None = None
    answer_count: int
    llm_enhancement_requested: bool = False
    llm_enhancement_available: bool = False
    llm_enhancement_applied: bool = False
    enhancement_style: EnhancementStyle | None = None
    llm_provider: str | None = None
    llm_model: str | None = None
    answers: list[GeneratedAnswerArtifact] = Field(default_factory=list)
    generic_notes: list[str] = Field(default_factory=list)
    bndes_specific_notes: list[str] = Field(default_factory=list)
    heuristic_notes: list[str] = Field(default_factory=list)
    llm_notes: list[str] = Field(default_factory=list)


class AskAnswersRequest(BaseModel):
    question: str = Field(min_length=1)


class CompareAnswersRequest(BaseModel):
    question: str = Field(min_length=1)


class RetrievalOnlyAnswerArtifact(BaseModel):
    answer: str
    evidence_explanation: str
    evidence_ids: list[str] = Field(default_factory=list)
    evidence_count: int = 0
    provider: str | None = None
    model: str | None = None
    notes: list[str] = Field(default_factory=list)


class FrameworkAnswerArtifact(BaseModel):
    answer: str
    deterministic_answer: str
    evidence_explanation: str
    formal_answer_basis: str | None = None
    formal_artifacts_used: list[str] = Field(default_factory=list)
    formal_links_used: list[str] = Field(default_factory=list)
    supporting_answer_ids: list[str] = Field(default_factory=list)
    llm_applied: bool = False
    provider: str | None = None
    model: str | None = None
    notes: list[str] = Field(default_factory=list)


class ComparativeAnswerResponse(BaseModel):
    question: str
    retrieval_only: RetrievalOnlyAnswerArtifact
    framework: FrameworkAnswerArtifact
    comparison_focus: list[str] = Field(default_factory=list)
    insight: str


class PresetQuestionSetArtifact(BaseModel):
    set_id: str
    title: str
    description: str
    questions: list[str] = Field(default_factory=list)


class RunComparativeQuestionSetResponse(BaseModel):
    set_id: str
    title: str
    description: str
    question_count: int
    comparisons: list[ComparativeAnswerResponse] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class AskAnswersResponse(BaseModel):
    question: str
    deterministic_answer: str
    displayed_answer: str
    llm_enhanced_answer: str | None = None
    deterministic_evidence_explanation: str
    formal_answer_basis: str | None = None
    formal_artifacts_used: list[str] = Field(default_factory=list)
    formal_evidence_explanation: str | None = None
    formal_links_used: list[str] = Field(default_factory=list)
    llm_evidence_explanation: str | None = None
    suggested_next_questions: list[str] = Field(default_factory=list)
    supporting_answer_ids: list[str] = Field(default_factory=list)
    llm_applied: bool = False
    provider: str | None = None
    model: str | None = None
    notes: list[str] = Field(default_factory=list)
