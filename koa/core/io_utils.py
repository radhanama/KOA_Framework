"""I/O helpers for pipeline jobs.

Jobs hand intermediate state to each other through ``write_json`` /
``read_json``. The framework defines an ``ArtifactStore`` abstraction —
projects install a concrete backend (e.g. Postgres in the QuemPUC instance);
the framework itself stays storage-agnostic.

If no project installs a store, an in-memory fallback is used so the
framework is still runnable in isolation/tests.
"""
from __future__ import annotations

import json
import threading
from contextvars import ContextVar
from pathlib import Path
from typing import Any, Protocol


class ArtifactStore(Protocol):
    """Persistence backend for pipeline JSON artifacts."""

    def read(self, key: str, default: Any) -> Any: ...
    def write(self, key: str, payload: Any) -> None: ...


class _InMemoryStore:
    """Default store — process-local dict. Used when no project registers
    a concrete backend (e.g. unit tests, framework-only runs)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {}

    def read(self, key: str, default: Any) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def write(self, key: str, payload: Any) -> None:
        with self._lock:
            self._data[key] = payload


class FileArtifactStore:
    """Store that writes each artifact as a JSON file at its own key (the path the job asked for).

    For instances that run without a database (local runs, CI, a single VM): the run directory
    then holds ``pipeline_run.json`` and every job artifact, readable without the framework.
    Writes are atomic (temporary file + replace).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()

    def read(self, key: str, default: Any) -> Any:
        path = Path(key)
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default

    def write(self, key: str, payload: Any) -> None:
        path = Path(key)
        with self._lock:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(path)


_default_store = _InMemoryStore()
_artifact_store_var: ContextVar[ArtifactStore | None] = ContextVar(
    "_artifact_store_var", default=None
)


def set_artifact_store(store: ArtifactStore | None) -> None:
    """Install (or clear) the active artifact store for the current context."""
    _artifact_store_var.set(store)


def get_artifact_store() -> ArtifactStore:
    """Return the active store, falling back to the in-memory default."""
    store = _artifact_store_var.get()
    return store if store is not None else _default_store


def ensure_directory(path: Path) -> Path:
    """Create ``path`` on disk if missing and return it.

    JSON artifacts are persisted through the active ``ArtifactStore`` (not on
    disk), but jobs still write Prolog ``.pl`` files via direct
    ``Path.write_text`` calls — those need the directory tree to exist.
    """
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path, default: Any = None) -> Any:
    """Look up the payload by path through the active store.

    Falls back to reading the actual file from disk for checked-in configs
    (e.g. ``manifest.json``) that were never written via ``write_json``.
    """
    key = str(path)
    sentinel = object()
    value = get_artifact_store().read(key, sentinel)
    if value is not sentinel:
        return value
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    if default is None:
        return {}
    return default


def write_json(path: Path, payload: Any) -> None:
    """Persist ``payload`` through the active store under ``str(path)``."""
    serialised = json.loads(
        json.dumps(payload, ensure_ascii=False, default=str)
    )
    get_artifact_store().write(str(path), serialised)


def clear_memory_store() -> None:
    """Reset the in-memory default store (test helper)."""
    _default_store._data.clear()  # noqa: SLF001
