from pathlib import Path

from pypdf import PdfReader


class PdfSourceAdapter:
    def read_text(self, path: Path) -> str:
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
