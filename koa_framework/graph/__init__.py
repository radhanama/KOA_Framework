"""
KOA Framework - Graph Database Module

Suporte para graph databases (Neo4j, etc.) como alternativa/complemento ao Prolog.
Permite ontologias semânticas descobertas via LLM armazenadas em grafos.

Note: SemanticQueryEngine and UnifiedEnricher are now base classes.
Domain-specific implementations are in instances/ directory.
"""

from .graph_engine import GraphEngine
from .neo4j_engine import Neo4jEngine, GraphQueryResult, normalize_relationship_type
from .semantic_graph_builder import BaseSemanticGraphBuilder, SemanticRelation
from .semantic_query_engine import BaseSemanticQueryEngine, SemanticSearchResult
from .local_llm_relations import create_local_llm_discover_function

from .competency_enricher import CompetencyGraphEnricher, CompetencyRelation, BaseCompetencyEnricher
from .unified_enricher import BaseUnifiedEnricher
from .semantic_enricher import BaseSemanticEnricher, SemanticRelation as ExtractedRelation

__all__ = [
    'GraphEngine',
    'Neo4jEngine',
    'GraphQueryResult',
    'normalize_relationship_type',
    'BaseSemanticGraphBuilder',
    'SemanticRelation',
    'BaseSemanticQueryEngine',
    'SemanticSearchResult',
    'create_local_llm_discover_function',
    'CompetencyGraphEnricher',
    'CompetencyRelation',
    'BaseCompetencyEnricher',
    'BaseUnifiedEnricher',
    'BaseSemanticEnricher',
    'ExtractedRelation',
]
