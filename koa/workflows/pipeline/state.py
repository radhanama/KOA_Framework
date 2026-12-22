"""Persistent state shared by the pipelines of one instance.

An instance usually has a construction pipeline (build the knowledge base for a
new partition: an area, a source, a corpus) and an incremental ingestion
pipeline (bring in what changed since the last run). Both need the same small,
durable state: which partitions are already built and, per source, the cursor
where the last ingestion stopped. ``PipelineState`` keeps it in one JSON file per
namespace, written atomically, outside the ephemeral artifact store.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from koa.core.paths import ARTIFACTS_DIR

MAX_RUNS = 50


@dataclass(slots=True)
class PipelineState:
    namespace: str
    path: Path
    data: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls, namespace: str, root: Path | None = None) -> "PipelineState":
        """Read the state of ``namespace`` (empty when it does not exist yet)."""
        path = (root or ARTIFACTS_DIR / "state") / f"{namespace}.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        data.setdefault("cursors", {})
        data.setdefault("built", {})
        data.setdefault("runs", [])
        return cls(namespace=namespace, path=path, data=data)

    def get_cursor(self, source: str) -> str | None:
        return self.data["cursors"].get(source)

    def set_cursor(self, source: str, value: str) -> None:
        self.data["cursors"][source] = value

    def is_built(self, partition: str) -> bool:
        return partition in self.data["built"]

    def mark_built(self, partition: str, **info: Any) -> None:
        self.data["built"][partition] = {"built_at": _now(), **info}

    def built(self) -> dict[str, dict[str, Any]]:
        return dict(self.data["built"])

    def record_run(self, pipeline_name: str, run_id: str, **info: Any) -> None:
        """Append a run summary, keeping the last ``MAX_RUNS``."""
        self.data["runs"].append({"pipeline": pipeline_name, "run_id": run_id, "at": _now(), **info})
        self.data["runs"] = self.data["runs"][-MAX_RUNS:]

    def save(self) -> None:
        """Write atomically: a crash mid-write never leaves a truncated state."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(self.path)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
