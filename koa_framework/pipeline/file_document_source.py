"""File-based document source — reads text files from a directory.

Default implementation for the original KOA workflow where documents
are plain text files on disk.
"""

import logging
from pathlib import Path
from typing import Dict, List, Any

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.document_source import DocumentSource

logger = logging.getLogger(__name__)


class FileDocumentSource(DocumentSource):
    """Reads text files from ``box.input_dir`` as documents.

    Each document dict has:
        - ``uid``: filename stem (e.g. ``"contract_01"``)
        - ``content``: full file text
        - ``file_path``: absolute path to the source file

    Parameters
    ----------
    file_extensions : list[str]
        Glob patterns to match (default ``["*.txt"]``).
    prompt_template : str | None
        Optional prompt template with ``{content}`` placeholder.
        If None, uses the agent's default.
    """

    def __init__(
        self,
        file_extensions: list[str] | None = None,
        prompt_template: str | None = None,
    ):
        self._extensions = file_extensions or ["*.txt"]
        self._prompt_template = prompt_template

    def fetch_documents(self, box: Box) -> List[Dict[str, Any]]:
        input_dir = Path(getattr(box, "input_dir", ""))
        if not input_dir.is_dir():
            return []

        files: list[Path] = []
        for ext in self._extensions:
            files.extend(input_dir.glob(ext))
        files = sorted(set(files))

        documents = []
        for f in files:
            documents.append({
                "uid": f.stem,
                "content": f.read_text(encoding="utf-8"),
                "file_path": str(f),
            })
        return documents

    def build_prompt(self, document: Dict[str, Any], **context) -> str:
        if self._prompt_template:
            return self._prompt_template.format(
                content=document["content"],
                **context,
            )
        # Default: just the raw content (the agent has its own default prompt)
        return document["content"]

    def validate(self, box: Box) -> bool:
        input_dir = Path(getattr(box, "input_dir", ""))
        if not input_dir.is_dir():
            return False
        for ext in self._extensions:
            if list(input_dir.glob(ext)):
                return True
        return False
