"""Ferramentas para persistir e consultar ontologias em Prolog."""

from .engine import PrologEngine
from .repository import PrologRepository
from .llm_assistant import LLMPrologQueryAssistant

__all__ = [
    "PrologEngine",
    "PrologRepository",
    "LLMPrologQueryAssistant",
]

