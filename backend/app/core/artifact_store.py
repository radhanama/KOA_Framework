from __future__ import annotations

import json
import logging
import os
import threading
from typing import Any

logger = logging.getLogger(__name__)


class ArtifactStore:
    """Persists pipeline artifacts to PostgreSQL.

    If PostgreSQL is not configured or unreachable, all operations are silent
    no-ops — callers should not depend on successful writes for correctness.
    """

    def __init__(self) -> None:
        self._conn: Any = None
        self._enabled = False
        self._lock = threading.Lock()
        self._try_connect()

    def _try_connect(self) -> None:
        dsn = os.getenv("POSTGRES_DSN", "").strip()
        if not dsn:
            logger.debug("ArtifactStore: POSTGRES_DSN not set — disk-only mode")
            return
        try:
            import psycopg2  # type: ignore[import]

            self._conn = psycopg2.connect(dsn)
            self._conn.autocommit = False
            self._ensure_schema()
            self._enabled = True
            logger.info("ArtifactStore connected to PostgreSQL")
        except Exception as exc:
            logger.warning("ArtifactStore: PostgreSQL unavailable (%s) — disk-only mode", exc)
            self._conn = None

    def _ensure_schema(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS pipeline_artifacts (
                    id BIGSERIAL PRIMARY KEY,
                    run_id TEXT NOT NULL DEFAULT '',
                    artifact_key TEXT NOT NULL,
                    job_id TEXT,
                    value_json TEXT NOT NULL,
                    created_at TIMESTAMPTZ DEFAULT NOW()
                )
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_artifacts_run_key
                ON pipeline_artifacts (run_id, artifact_key)
            """)
            cur.execute("""
                CREATE INDEX IF NOT EXISTS idx_artifacts_job_id
                ON pipeline_artifacts (job_id)
                WHERE job_id IS NOT NULL
            """)
        self._conn.commit()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def save(self, run_id: str, artifact_key: str, value: Any) -> None:
        """Persist an artifact. Silent no-op if PostgreSQL is unavailable."""
        if not self._enabled or self._conn is None:
            return
        raw = self._to_dict(value)
        if raw is None:
            return
        job_id: str | None = raw.get("job_id") if isinstance(raw, dict) else None
        value_json = json.dumps(raw, ensure_ascii=False, default=str)
        try:
            with self._lock:
                with self._conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO pipeline_artifacts (run_id, artifact_key, job_id, value_json)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (run_id or "", artifact_key, job_id, value_json),
                    )
                self._conn.commit()
        except Exception as exc:
            logger.warning("ArtifactStore.save failed for %s/%s: %s", run_id, artifact_key, exc)
            try:
                self._conn.rollback()
            except Exception:
                pass

    def load(self, run_id: str, artifact_key: str) -> dict[str, Any] | None:
        """Load the most recent artifact for a given run_id + key."""
        if not self._enabled or self._conn is None:
            return None
        try:
            with self._lock:
                with self._conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT value_json FROM pipeline_artifacts
                        WHERE run_id = %s AND artifact_key = %s
                        ORDER BY created_at DESC LIMIT 1
                        """,
                        (run_id, artifact_key),
                    )
                    row = cur.fetchone()
            return json.loads(row[0]) if row else None
        except Exception as exc:
            logger.warning("ArtifactStore.load failed: %s", exc)
            return None

    def load_by_job_id(self, job_id: str) -> dict[str, Any] | None:
        """Load the most recent artifact saved with the given job_id."""
        if not self._enabled or self._conn is None:
            return None
        try:
            with self._lock:
                with self._conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT value_json FROM pipeline_artifacts
                        WHERE job_id = %s
                        ORDER BY created_at DESC LIMIT 1
                        """,
                        (job_id,),
                    )
                    row = cur.fetchone()
            return json.loads(row[0]) if row else None
        except Exception as exc:
            logger.warning("ArtifactStore.load_by_job_id failed for %s: %s", job_id, exc)
            return None

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None
            self._enabled = False

    @staticmethod
    def _to_dict(value: Any) -> dict | list | None:
        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")
        if isinstance(value, (dict, list)):
            return value
        return None


_store: ArtifactStore | None = None


def get_artifact_store() -> ArtifactStore:
    global _store
    if _store is None:
        _store = ArtifactStore()
    return _store
