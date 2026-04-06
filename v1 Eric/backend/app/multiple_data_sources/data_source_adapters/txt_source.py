from pathlib import Path


class TxtSourceAdapter:
    def read_text(self, path: Path) -> str:
        return path.read_text(encoding="utf-8", errors="ignore")
