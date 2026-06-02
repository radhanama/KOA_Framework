from datetime import datetime, timezone
from pathlib import Path

from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.core.text_utils import slugify
from koa.features.multiple_data_sources.schemas import SourceRecord


class SourceRegistry:
    def __init__(self) -> None:
        self.registry_dir = ensure_directory(ARTIFACTS_DIR / "multiple_data_sources")
        self.registry_file = self.registry_dir / "sources.json"
        self._seed_defaults()

    def list_sources(self) -> list[SourceRecord]:
        payload = read_json(self.registry_file, default=[])
        return [SourceRecord.model_validate(item) for item in payload]

    def save_sources(self, sources: list[SourceRecord]) -> None:
        write_json(self.registry_file, [source.model_dump(mode="json") for source in sources])

    def upsert(self, name: str, path: str) -> SourceRecord:
        sources = self.list_sources()
        path_obj = Path(path)
        record = SourceRecord(
            source_id=slugify(f"{name}_{path}"),
            name=name,
            path=str(path_obj),
            exists=path_obj.exists(),
            created_at=datetime.now(timezone.utc),
        )
        remaining = [source for source in sources if source.source_id != record.source_id]
        remaining.append(record)
        self.save_sources(remaining)
        return record

    def select(self, source_id: str, selected_file_paths: list[str]) -> SourceRecord:
        sources = self.list_sources()
        updated: list[SourceRecord] = []
        chosen: SourceRecord | None = None

        for source in sources:
            is_selected = source.source_id == source_id
            current = source.model_copy(
                update={
                    "is_selected": is_selected,
                    "selected_file_paths": selected_file_paths if is_selected else [],
                    "exists": Path(source.path).exists(),
                }
            )
            updated.append(current)
            if is_selected:
                chosen = current

        self.save_sources(updated)
        if chosen is None:
            raise ValueError(f"Source '{source_id}' was not found.")
        return chosen

    def get(self, source_id: str) -> SourceRecord | None:
        for source in self.list_sources():
            if source.source_id == source_id:
                return source.model_copy(update={"exists": Path(source.path).exists()})
        return None

    def _seed_defaults(self) -> None:
        if self.registry_file.exists():
            return
        self.save_sources([])
