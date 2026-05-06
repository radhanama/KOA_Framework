from datetime import datetime

from pydantic import BaseModel, Field

from app.core.models.common import ProviderName


class ProviderOption(BaseModel):
    id: ProviderName
    label: str


class SessionCreateRequest(BaseModel):
    provider: ProviderName
    api_key: str = Field(default="", description="Plain API key captured in the Phase 1 UI.")
    llm_model: str | None = None
    user_information_needs: str = Field(min_length=1)
    decision_policies: str | None = None
    case_name: str | None = None
    allow_user_clarifications: bool = True


class ClarificationCommitment(BaseModel):
    commitment_id: str
    category: str
    question: str
    selected_option: str
    rationale: str | None = None
    source_stage: str
    policy_key: str | None = None
    formal_rule: str | None = None
    affected_stages: list[str] = Field(default_factory=list)
    expected_after_state: str | None = None
    created_at: datetime


class SessionReadResponse(BaseModel):
    session_id: str
    provider: ProviderName
    llm_model: str | None = None
    user_information_needs: str
    decision_policies: str | None = None
    case_name: str | None = None
    has_api_key: bool
    allow_user_clarifications: bool = True
    created_at: datetime
    clarification_commitments: list[ClarificationCommitment] = Field(default_factory=list)


class SessionRecord(BaseModel):
    session_id: str
    provider: ProviderName
    llm_model: str | None = None
    user_information_needs: str
    decision_policies: str | None = None
    case_name: str | None = None
    api_key: str = ""
    allow_user_clarifications: bool = True
    created_at: datetime
    clarification_commitments: list[ClarificationCommitment] = Field(default_factory=list)

    @property
    def has_api_key(self) -> bool:
        return bool(self.api_key.strip())


class SessionCreateResponse(BaseModel):
    session_id: str
    provider: ProviderName
    llm_model: str | None = None
    case_name: str | None = None
    user_information_needs_preview: str
    decision_policies: str | None = None
    has_api_key: bool
    allow_user_clarifications: bool = True
    created_at: datetime
    clarification_commitments: list[ClarificationCommitment] = Field(default_factory=list)


class ClarificationCommitmentCreateRequest(BaseModel):
    session_id: str
    category: str
    question: str
    selected_option: str
    rationale: str | None = None
    source_stage: str
    policy_key: str | None = None
    formal_rule: str | None = None
    affected_stages: list[str] = Field(default_factory=list)
    expected_after_state: str | None = None
