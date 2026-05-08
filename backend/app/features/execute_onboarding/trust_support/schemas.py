from pydantic import BaseModel, Field


class TrustSupportArtifact(BaseModel):
    contract_id: str
    source_path: str
    generated_steps: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    provenance_summary: str
