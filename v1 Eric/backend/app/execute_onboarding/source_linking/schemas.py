from pydantic import BaseModel, Field


class ClauseSourceLink(BaseModel):
    clause_id: str
    source_path: str
    source_name: str
    evidence_excerpt: str


class SourceLinksArtifact(BaseModel):
    contract_id: str
    links: list[ClauseSourceLink] = Field(default_factory=list)
