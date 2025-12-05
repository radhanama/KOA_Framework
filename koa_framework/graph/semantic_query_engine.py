"""
Semantic Query Engine - Base class for semantic search in Neo4j graphs.

Generic implementation that can be extended by domain-specific instances.
Domain-specific queries should be implemented in instances/ directory.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from .neo4j_engine import Neo4jEngine
import logging


logger = logging.getLogger(__name__)


@dataclass
class SemanticSearchResult:
    """Semantic search result."""
    document_id: str
    title: str
    matched_concept: str
    search_type: str  # 'direct', 'chain', 'semantic', etc.
    relevance: float
    semantic_chain: Optional[List[str]] = None  # Concept chain
    relation_type: Optional[str] = None  # Relationship type used
    explanation: Optional[str] = None  # Relation explanation
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'document_id': self.document_id,
            'title': self.title,
            'matched_concept': self.matched_concept,
            'search_type': self.search_type,
            'relevance': self.relevance,
            'semantic_chain': self.semantic_chain,
            'relation_type': self.relation_type,
            'explanation': self.explanation
        }


class BaseSemanticQueryEngine:
    """
    Base class for semantic query engines.
    
    Provides generic graph navigation methods. Domain-specific implementations
    should extend this class and implement custom queries.
    
    Subclasses should override:
    - search_direct(): Domain-specific direct search
    - search_semantic(): Domain-specific semantic chain search
    - search_by_relation_type(): Domain-specific relation-based search
    """
    
    def __init__(self, engine: Optional[Neo4jEngine] = None):
        """
        Inicializa query engine.
        
        Args:
            engine: Neo4jEngine (cria novo se None)
        """
        self.engine = engine or Neo4jEngine()
    
    def search_direct(
        self,
        conceito: str,
        limit: int = 50
    ) -> List[SemanticSearchResult]:
        """
        Direct search: documents related to the concept.
        
        Must be implemented by subclass with domain-specific query.
        """
        raise NotImplementedError("Subclasses must implement search_direct()")
    
    def search_semantic(
        self,
        conceito: str,
        max_depth: int = 2,
        limit: int = 100
    ) -> List[SemanticSearchResult]:
        """
        Busca semântica: documentos sobre conceito OU conceitos relacionados.
        
        Must be implemented by subclass with domain-specific query.
        """
        raise NotImplementedError("Subclasses must implement search_semantic()")
    
    def search_by_relation_type(
        self,
        conceito: str,
        relation_type: str,
        direction: str = 'incoming',
        limit: int = 50
    ) -> List[SemanticSearchResult]:
        """
        Busca documentos via tipo específico de relacionamento.
        
        Must be implemented by subclass with domain-specific query.
        """
        raise NotImplementedError("Subclasses must implement search_by_relation_type()")
    
    def get_related_concepts(
        self,
        conceito: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Retorna conceitos relacionados com seus tipos de relacionamento.
        
        Generic implementation - can be overridden if needed.
        """
        query = """
        MATCH (c:Conceito {id: $conceito})-[r]-(related:Conceito)
        WHERE type(r) <> 'PERTENCE_A'
        RETURN DISTINCT
            related.id as conceito,
            related.nome as nome,
            type(r) as tipo_relacao,
            r.explicacao as explicacao,
            r.confianca as confianca,
            CASE 
                WHEN startNode(r) = c THEN 'outgoing'
                ELSE 'incoming'
            END as direcao
        ORDER BY r.confianca DESC
        LIMIT $limit
        """
        
        result = self.engine.query(query, {'conceito': conceito, 'limit': limit})
        return [dict(r) for r in result]
    
    def explore_concept_network(
        self,
        conceito: str,
        depth: int = 1,
        min_confidence: float = 0.5
    ) -> Dict[str, Any]:
        """
        Explora rede semântica ao redor de um conceito.
        
        Generic implementation - can be overridden if needed.
        """
        query = f"""
        MATCH path = (c:Conceito {{id: $conceito}})-[r*1..{depth}]-(other:Conceito)
        WHERE ALL(rel in relationships(path) 
                  WHERE type(rel) <> 'PERTENCE_A'
                    AND rel.confianca >= $min_conf)
        
        WITH nodes(path) as nodes, relationships(path) as rels
        UNWIND nodes as node
        WITH collect(DISTINCT {{
            id: node.id, 
            nome: node.nome, 
            frequencia: node.frequencia
        }}) as all_nodes, rels
        
        UNWIND rels as rel
        WITH all_nodes, collect(DISTINCT {{
            source: startNode(rel).id,
            target: endNode(rel).id,
            type: type(rel),
            confianca: rel.confianca,
            explicacao: rel.explicacao
        }}) as all_edges
        
        RETURN all_nodes as nodes, all_edges as edges
        """
        
        result = self.engine.query(query, {
            'conceito': conceito,
            'min_conf': min_confidence
        })
        
        if result:
            return {
                'nodes': result[0]['nodes'],
                'edges': result[0]['edges']
            }
        
        return {'nodes': [], 'edges': []}
    
    def close(self):
        """Fecha conexão."""
        if hasattr(self, 'engine'):
            self.engine.close()


# Backward compatibility alias
SemanticQueryEngine = BaseSemanticQueryEngine
