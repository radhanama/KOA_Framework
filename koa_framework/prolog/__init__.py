"""Ferramentas para persistir e consultar ontologias em Prolog."""

from .engine import PrologEngine
from .repository import PrologRepository
from .llm_assistant import LLMPrologQueryAssistant
from .neo4j_prolog_bridge import BaseNeo4jPrologBridge, BaseDomainMapper, PrologFact

__all__ = [
    "PrologEngine",
    "PrologRepository",
    "LLMPrologQueryAssistant",
    "BaseNeo4jPrologBridge",
    "BaseDomainMapper",
    "PrologFact",
]

