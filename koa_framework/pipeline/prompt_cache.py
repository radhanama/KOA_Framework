"""Prompt Cache — store/retrieve LLM-generated grounding prompts.

Provides an abstract base ``PromptCache`` and a zero-dependency
``SqlitePromptCache`` that works out of the box with Python's built-in
``sqlite3`` module.

Projects that use other databases (Neo4j, Postgres, …) can subclass
``PromptCache`` and override ``get_cached_prompt`` / ``save_prompt``.

Schema (SQLite default):
    Table: ontology_grounding_prompts
    Columns:
        ontology_name   TEXT PRIMARY KEY
        ontology_hash   TEXT
        prompt_text     TEXT
        analysis_summary TEXT
        created_at      TEXT (ISO-8601)
"""

from __future__ import annotations

import datetime
import logging
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════════
#  Abstract base
# ═════════════════════════════════════════════════════════════════════════

class PromptCache(ABC):
    """Abstract interface for caching ontology grounding prompts.

    Subclass this to use a different backend (Neo4j, Postgres, etc.).
    """

    @abstractmethod
    def get_cached_prompt(self, ontology_name: str, ontology_hash: str) -> Optional[str]:
        """Return the cached prompt text if the hash matches, else ``None``."""

    @abstractmethod
    def save_prompt(
        self,
        ontology_name: str,
        ontology_hash: str,
        prompt_text: str,
        analysis_summary: str = "",
    ) -> None:
        """Persist a generated prompt for future reuse."""


# ═════════════════════════════════════════════════════════════════════════
#  SQLite implementation (default — zero extra dependencies)
# ═════════════════════════════════════════════════════════════════════════

_DEFAULT_DB_NAME = "koa_prompt_cache.db"


class SqlitePromptCache(PromptCache):
    """Cache grounding prompts in a local SQLite database.

    Args:
        db_path: path to the ``.db`` file.  When *None*, defaults to
                 ``<cwd>/koa_prompt_cache.db``.
    """

    def __init__(self, db_path: str | Path | None = None):
        if db_path is None:
            db_path = Path.cwd() / _DEFAULT_DB_NAME
        self.db_path = Path(db_path)
        self._ensure_table()

    # ── schema ───────────────────────────────────────────────────────────

    def _ensure_table(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS ontology_grounding_prompts (
                    ontology_name    TEXT PRIMARY KEY,
                    ontology_hash    TEXT NOT NULL,
                    prompt_text      TEXT NOT NULL,
                    analysis_summary TEXT DEFAULT '',
                    created_at       TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    # ── PromptCache interface ────────────────────────────────────────────

    def get_cached_prompt(self, ontology_name: str, ontology_hash: str) -> Optional[str]:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    "SELECT prompt_text, ontology_hash "
                    "FROM ontology_grounding_prompts "
                    "WHERE ontology_name = ?",
                    (ontology_name,),
                ).fetchone()

            if row is None:
                return None

            stored_prompt, stored_hash = row
            if stored_hash == ontology_hash:
                logger.info(f"  ♻️  Cached prompt found for {ontology_name}")
                return stored_prompt

            logger.info(
                f"  🔄 Ontology {ontology_name} changed (hash mismatch), "
                f"regenerating prompt…"
            )
            return None
        except Exception as exc:
            logger.warning(f"Error reading prompt cache: {exc}")
            return None

    def save_prompt(
        self,
        ontology_name: str,
        ontology_hash: str,
        prompt_text: str,
        analysis_summary: str = "",
    ) -> None:
        try:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO ontology_grounding_prompts
                        (ontology_name, ontology_hash, prompt_text,
                         analysis_summary, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(ontology_name) DO UPDATE SET
                        ontology_hash    = excluded.ontology_hash,
                        prompt_text      = excluded.prompt_text,
                        analysis_summary = excluded.analysis_summary,
                        created_at       = excluded.created_at
                    """,
                    (
                        ontology_name,
                        ontology_hash,
                        prompt_text,
                        analysis_summary,
                        datetime.datetime.now().isoformat(),
                    ),
                )
            logger.info(f"  💾 Prompt saved (SQLite) for {ontology_name}")
        except Exception as exc:
            logger.warning(f"Error saving prompt to SQLite: {exc}")
