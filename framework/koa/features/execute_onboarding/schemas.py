from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact
from app.features.execute_onboarding.trust_support.schemas import TrustSupportArtifact

OnboardingStatus = Literal["pending", "completed", "failed"]


class OnboardedContractArtifact(BaseModel):
    contract_id: str
    source_path: str
    file_type: str
    text_length: int
    clause_count: int
    contract_model_path: str
    contract_prolog_path: str | None = None
    source_links_path: str
    trust_report_path: str


class OnboardingAlignmentIssue(BaseModel):
    contract_id: str
    issue_type: str
    field: str
    severity: str
    clause_id: str | None = None
    title: str | None = None
    message: str | None = None
    why_it_happened: str | None = None
    action_taken: str | None = None
    bootstrap_status: str | None = None


class OnboardingAmbiguityIssue(BaseModel):
    contract_id: str
    issue_type: str
    question: str
    resolution_mode: Literal["auto", "assistive", "strict"]
    context_excerpt: str | None = None


class OnboardingDisambiguationEvent(BaseModel):
    contract_id: str
    resolved_by: str
    question: str
    selected_option: str | None = None
    rejected_option: str | None = None
    comparison_summary: str | None = None
    rationale: str
    decision_factors: list[str] = Field(default_factory=list)
    likely_sections: list[str] = Field(default_factory=list)


class OnboardingRequest(BaseModel):
    source_id: str
    file_paths: list[str] = Field(default_factory=list)
    session_id: str | None = None
    use_llm_disambiguation: bool = True
    ontology_bootstrap_job_id: str | None = None
    governed_mode: bool = False
    disambiguation_mode: Literal["auto", "assistive", "strict"] = "auto"


class OnboardingJobResponse(BaseModel):
    job_id: str
    status: OnboardingStatus
    source_id: str
    source_name: str
    file_count: int
    created_at: datetime
    completed_at: datetime | None = None
    artifact_directory: str
    contracts: list[OnboardedContractArtifact] = Field(default_factory=list)
    message: str | None = None
    governed_mode: bool = False
    ontology_bootstrap_job_id: str | None = None
    alignment_report_path: str | None = None
    ambiguity_report_path: str | None = None
    disambiguation_log_path: str | None = None
    alignment_issues: list[OnboardingAlignmentIssue] = Field(default_factory=list)
    ambiguity_issues: list[OnboardingAmbiguityIssue] = Field(default_factory=list)
    disambiguation_events: list[OnboardingDisambiguationEvent] = Field(default_factory=list)


class OnboardingContractDetailResponse(BaseModel):
    contract: ContractModelArtifact
    source_links: SourceLinksArtifact
    trust_report: TrustSupportArtifact
    contract_prolog: str | None = None
    alignment_issues: list[OnboardingAlignmentIssue] = Field(default_factory=list)
    ambiguity_issues: list[OnboardingAmbiguityIssue] = Field(default_factory=list)
    disambiguation_events: list[OnboardingDisambiguationEvent] = Field(default_factory=list)
