from pathlib import Path

from app.core.text_utils import slugify
from app.features.multiple_data_sources.data_source_adapters.base import BaseDataSourceAdapter
from app.features.multiple_data_sources.schemas import SourceFileItem


class DirectorySourceAdapter(BaseDataSourceAdapter):
    def list_files(self, path: Path) -> list[SourceFileItem]:
        if not path.exists() or not path.is_dir():
            return []

        items: list[SourceFileItem] = []
        for current in sorted(path.iterdir(), key=lambda item: item.name.lower()):
            extension = current.suffix.lower().lstrip(".")
            if current.is_file() and extension in {"txt", "pdf"}:
                items.append(
                    SourceFileItem(
                        file_id=slugify(str(current)),
                        name=current.name,
                        path=str(current),
                        extension=extension,  # type: ignore[arg-type]
                        size_bytes=current.stat().st_size,
                    )
                )
        return items
