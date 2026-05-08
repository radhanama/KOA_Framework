import os
from pathlib import Path


class PrologRepository:
    """Gerencia arquivos .pl associados a documentos e versões.

    Essa classe não existe diretamente nos notebooks, mas organiza a saída
    dos agentes OntologyGeneration/Refinement, seguindo a especificação técnica.
    """

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path_for_doc(self, doc_id: str) -> Path:
        safe_id = doc_id.replace("/", "_")
        return self.base_dir / f"{safe_id}.pl"

    def save(self, doc_id: str, ontology: str) -> str:
        path = self._path_for_doc(doc_id)
        with open(path, "w", encoding="utf-8") as f:
            f.write(ontology)
        return str(path)

    def load(self, doc_id: str) -> str:
        path = self._path_for_doc(doc_id)
        if not path.exists():
            raise FileNotFoundError(f"No ontology found for doc_id={doc_id} at {path}")
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
