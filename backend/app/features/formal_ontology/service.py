from pathlib import Path

from app.core.io_utils import read_json
from app.core.paths import APP_DIR
from app.features.formal_ontology.schemas import (
    BaseOntologyDocument,
    BaseOntologyRecord,
    FormalOntologyListResponse,
)


class FormalOntologyService:
    def __init__(self) -> None:
        self.base_dir = APP_DIR / "formal_ontology" / "base_ontologies"
        self.manifest_path = self.base_dir / "manifest.json"

    def list_base_ontologies(self) -> FormalOntologyListResponse:
        payload = read_json(self.manifest_path, default={"ontologies": []})
        return FormalOntologyListResponse.model_validate(payload)

    def get_base_ontology(self, ontology_id: str) -> BaseOntologyDocument | None:
        manifest = self.list_base_ontologies()
        record = next((item for item in manifest.ontologies if item.ontology_id == ontology_id), None)
        if record is None:
            return None
        path = Path(record.path)
        if not path.is_absolute():
            path = (self.base_dir / path).resolve()
        if not path.exists():
            return None
        return BaseOntologyDocument(record=record, content=path.read_text(encoding="utf-8"))
