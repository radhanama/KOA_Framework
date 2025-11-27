"""
KOA Framework - Graph Database Module

Suporte para graph databases (Neo4j, etc.) como alternativa/complemento ao Prolog.
Permite ontologias semânticas descobertas via LLM armazenadas em grafos.
"""

from .neo4j_engine import Neo4jEngine, GraphQueryResult, normalize_relationship_type
from .semantic_graph_builder import SemanticGraphBuilder, SemanticRelation
from .semantic_query_engine import SemanticQueryEngine, SemanticSearchResult
from .local_llm_relations import create_local_llm_discover_function

from .competency_enricher import CompetencyGraphEnricher, CompetencyRelation
from .unified_enricher import UnifiedEnricher

__all__ = [
    'Neo4jEngine',
    'GraphQueryResult',
    'normalize_relationship_type',
    'SemanticGraphBuilder',
    'SemanticRelation',
    'SemanticQueryEngine',

    'SemanticSearchResult',
    'create_local_llm_discover_function',
    'CompetencyGraphEnricher',
    'CompetencyRelation',
    'UnifiedEnricher',
]
