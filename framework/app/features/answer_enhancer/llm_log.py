"""Thread-local context for logging LLM calls to a JSONL file per pipeline run."""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

_local = threading.local()


def set_context(run_dir: Path, stage_name: str) -> None:
    _local.log_file = run_dir / "llm_calls.jsonl"
    _local.stage_name = stage_name


def clear_context() -> None:
    _local.log_file = None
    _local.stage_name = None


def log_call(
    *,
    provider: str,
    model: str,
    prompt: str,
    response: str | None,
    duration_ms: int,
    status: str,
    error: str | None = None,
) -> None:
    log_file: Path | None = getattr(_local, "log_file", None)
    if log_file is None:
        return
    stage: str = getattr(_local, "stage_name", "") or ""
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "provider": provider,
        "model": model,
        "prompt": prompt,
        "response": response,
        "duration_ms": duration_ms,
        "status": status,
    }
    if error is not None:
        entry["error"] = error
    try:
        with log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass
