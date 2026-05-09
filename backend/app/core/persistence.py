from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# Large list fields that would bloat Neo4j node properties — stored as count only
_LIST_FIELDS = frozenset({
    "entities", "relations", "contracts", "criteria", "evidences", "links",
    "condition_assessments", "gaps", "ambiguities", "question_frames", "concepts",
    "signatures", "mappings", "conditions", "clauses", "disambiguation_events",
    "alignment_issues", "ambiguity_issues",
})


class JobPersister:
    """Persists pipeline job completions to Neo4j alongside disk artifacts.

    If Neo4j is not reachable or not configured, all operations are silent no-ops —
    the disk-based artifact flow continues unchanged.
    """

    def __init__(self) -> None:
        self._driver: Any = None
        self._enabled = False
        self._try_connect()

    def _try_connect(self) -> None:
        uri = os.getenv("NEO4J_URI", "").strip()
        user = os.getenv("NEO4J_USER", "neo4j").strip()
        password = os.getenv("NEO4J_PASSWORD", "").strip()
        if not uri or not password:
            logger.debug("JobPersister: NEO4J_URI/NEO4J_PASSWORD not set — disk-only mode")
            return
        try:
            from neo4j import GraphDatabase  # type: ignore[import]
            self._driver = GraphDatabase.driver(uri, auth=(user, password))
            self._driver.verify_connectivity()
            self._enabled = True
            logger.info("JobPersister connected to Neo4j at %s", uri)
        except Exception as error:
            logger.warning("JobPersister: Neo4j unavailable (%s) — disk-only mode", error)
            self._driver = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    def persist(self, job_name: str, job_id: str, response: Any) -> None:
        """Persist a job completion to Neo4j. Silent no-op if Neo4j is unavailable."""
        if not self._enabled or self._driver is None:
            return
        try:
            props = self._extract_props(job_name, job_id, response)
            with self._driver.session() as session:
                session.run(
                    """
                    MERGE (j:PipelineJob {job_id: $job_id})
                    SET j += $props
                    """,
                    job_id=job_id,
                    props=props,
                )
            logger.debug("JobPersister: saved %s/%s to Neo4j", job_name, job_id)
        except Exception as error:
            logger.warning("JobPersister.persist failed for %s/%s: %s", job_name, job_id, error)

    def _extract_props(self, job_name: str, job_id: str, response: Any) -> dict[str, Any]:
        props: dict[str, Any] = {"job_name": job_name, "job_id": job_id, "status": "completed"}
        if response is None:
            return props

        raw: dict[str, Any] = (
            response.model_dump(mode="json")
            if hasattr(response, "model_dump")
            else response
            if isinstance(response, dict)
            else {}
        )

        for key, value in raw.items():
            if key in _LIST_FIELDS:
                if isinstance(value, list):
                    props[f"{key}_count"] = len(value)
                continue
            if isinstance(value, (str, int, float, bool)):
                props[key] = value
            elif isinstance(value, dict):
                serialized = json.dumps(value, ensure_ascii=False)
                if len(serialized) < 2000:
                    props[key] = serialized
            # datetime already serialized to str by model_dump(mode="json")

        return props

    def close(self) -> None:
        if self._driver is not None:
            try:
                self._driver.close()
            except Exception:
                pass
            self._driver = None
            self._enabled = False


_persister: JobPersister | None = None


def get_persister() -> JobPersister:
    global _persister
    if _persister is None:
        _persister = JobPersister()
    return _persister
