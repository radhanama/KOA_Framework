from pathlib import Path

from app.core.io_utils import read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.knowledge_base.schemas import KnowledgeBaseDocument


class KnowledgeBaseService:
    def __init__(self) -> None:
        self.knowledge_bases_dir = ARTIFACTS_DIR / "knowledge_base"

    def get_knowledge_base(self, knowledge_base_id: str) -> KnowledgeBaseDocument | None:
        knowledge_base_path = self.knowledge_bases_dir / knowledge_base_id / "knowledge_base.json"
        payload = read_json(Path(knowledge_base_path), default=None)
        if payload is None:
            return None
        return KnowledgeBaseDocument.model_validate(payload)
