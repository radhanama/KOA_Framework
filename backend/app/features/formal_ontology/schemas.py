from pydantic import BaseModel, Field


class BaseOntologyRecord(BaseModel):
    ontology_id: str
    name: str
    version: str
    description: str
    path: str
    format: str = "prolog"
    created_from: str
    notes: list[str] = Field(default_factory=list)


class BaseOntologyDocument(BaseModel):
    record: BaseOntologyRecord
    content: str


class FormalOntologyListResponse(BaseModel):
    ontologies: list[BaseOntologyRecord] = Field(default_factory=list)
