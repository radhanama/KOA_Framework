"""Abstract prompt cache used by domain-specific implementations (e.g.
``Neo4jPromptCache`` in QuemPUC's enrichment jobs).
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class PromptCache(ABC):
    """Cache for generated LLM prompts (keyed by an opaque key string)."""

    @abstractmethod
    def get(self, key: str) -> str | None:  # pragma: no cover - interface
        ...

    @abstractmethod
    def set(self, key: str, value: str) -> None:  # pragma: no cover - interface
        ...
