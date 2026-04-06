from typing import Any, Literal

from pydantic import BaseModel, Field


PolicyResolutionKind = Literal["threshold", "equivalence", "conflict_resolution", "scope_rule"]


class DomainPolicyItem(BaseModel):
    policy_key: str
    label: str
    description: str
    resolution_kind: PolicyResolutionKind
    selected_option: str
    allowed_options: list[str] = Field(default_factory=list)
    formal_rule: str
    source: str = "default"
    rationale: str | None = None


class DomainPolicySnapshot(BaseModel):
    profile_id: str
    profile_name: str
    profile_version: str
    domain: str
    items: list[DomainPolicyItem] = Field(default_factory=list)
    commitments_applied: int = 0
    notes: list[str] = Field(default_factory=list)


class DomainGapResolution(BaseModel):
    policy_key: str
    selected_option: str
    formal_rule: str
    affected_stages: list[str] = Field(default_factory=list)
    expected_after_state: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
