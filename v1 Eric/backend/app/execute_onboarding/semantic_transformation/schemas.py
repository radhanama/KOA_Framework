from pydantic import BaseModel, Field


class ClauseArtifact(BaseModel):
    clause_id: str
    title: str
    text: str
    evidence_excerpt: str


class ContractModelArtifact(BaseModel):
    contract_id: str
    source_path: str
    source_name: str
    file_type: str
    text_length: int
    metadata: dict[str, str | int]
    clauses: list[ClauseArtifact] = Field(default_factory=list)
    raw_text_preview: str
