"""
Semantic Query Engine - Busca semântica em grafos Neo4j.

Permite queries semânticas explorando relacionamentos descobertos pelo LLM.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from .neo4j_engine import Neo4jEngine
import logging


logger = logging.getLogger(__name__)


@dataclass
class SemanticSearchResult:
    """Resultado de busca semântica."""
    document_id: str
    titulo: str
    matched_concept: str
    search_type: str  # 'direct', 'chain', 'semantic', etc.
    relevance: float
    semantic_chain: Optional[List[str]] = None  # Cadeia de conceitos
    relation_type: Optional[str] = None  # Tipo de relacionamento usado
    explanation: Optional[str] = None  # Explicação da relação
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'document_id': self.document_id,
            'titulo': self.titulo,
            'matched_concept': self.matched_concept,
            'search_type': self.search_type,
            'relevance': self.relevance,
            'semantic_chain': self.semantic_chain,
            'relation_type': self.relation_type,
            'explanation': self.explanation
        }


class SemanticQueryEngine:
    """
    Motor de busca semântica para grafos Neo4j.
    
    Funcionalidades:
    - Busca direta por conceito
    - Busca por cadeia semântica (conceitos relacionados)
    - Busca por tipo de relacionamento específico
    - Exploração de rede semântica
    
    Example:
        ```python
        from koa_framework.graph import Neo4jEngine, SemanticQueryEngine
        
        engine = Neo4jEngine()
        query_engine = SemanticQueryEngine(engine)
        
        # Busca semântica
        results = query_engine.search_semantic(
            conceito="machine_learning",
            max_depth=2,
            limit=20
        )
        
        # Busca por tipo de relacionamento
        results = query_engine.search_by_relation_type(
            conceito="meio_ambiente",
            relation_type="BENEFICIA"
        )
        ```
    """
    
    def __init__(self, engine: Optional[Neo4jEngine] = None):
        """
        Inicializa query engine.
        
        Args:
            engine: Neo4jEngine (cria novo se None)
        """
        self.engine = engine or Neo4jEngine()
    
    # =========================================================================
    # Direct Search
    # =========================================================================
    
    def search_direct(
        self,
        conceito: str,
        limit: int = 50
    ) -> List[SemanticSearchResult]:
        """
        Busca direta: documentos que mencionam o conceito.
        
        Args:
            conceito: ID do conceito
            limit: Limite de resultados
        
        Returns:
            Lista de SemanticSearchResult
        """
        query = """
        MATCH (c:Conceito {id: $conceito})
        MATCH (p:Producao)-[m:MENCIONA]->(c)
        RETURN 
            p.ontologyId as doc_id,
            p.titulo as titulo,
            c.id as matched,
            m.relevancia as relevance
        ORDER BY m.relevancia DESC
        LIMIT $limit
        """
        
        result = self.engine.query(query, {'conceito': conceito, 'limit': limit})
        
        return [
            SemanticSearchResult(
                document_id=r['doc_id'],
                titulo=r['titulo'],
                matched_concept=r['matched'],
                search_type='direct',
                relevance=r['relevance'] or 1.0
            )
            for r in result
        ]
    
    # =========================================================================
    # Semantic Search (Chain)
    # =========================================================================
    
    def search_semantic(
        self,
        conceito: str,
        max_depth: int = 2,
        limit: int = 100
    ) -> List[SemanticSearchResult]:
        """
        Busca semântica: documentos sobre conceito OU conceitos relacionados.
        
        Explora cadeia de relacionamentos até max_depth.
        
        Args:
            conceito: ID do conceito
            max_depth: Profundidade máxima da cadeia
            limit: Limite de resultados
        
        Returns:
            Lista de SemanticSearchResult
        """
        # Monta range de profundidade
        if max_depth == 1:
            depth_range = "*1"
        else:
            depth_range = f"*1..{max_depth}"
        
        query = f"""
        MATCH (c:Conceito {{id: $conceito}})
        
        // Busca direta
        OPTIONAL MATCH (p1:Producao)-[m1:MENCIONA]->(c)
        
        // Busca via relacionamentos semânticos
        OPTIONAL MATCH path = (related:Conceito)-[r{depth_range}]-(c)
        WHERE ALL(rel in relationships(path) 
                  WHERE type(rel) <> 'MENCIONA' AND type(rel) <> 'PERTENCE_A')
        OPTIONAL MATCH (p2:Producao)-[m2:MENCIONA]->(related)
        
        WITH DISTINCT p1, p2, m1, m2, c, related,
             relationships(path) as rels,
             [n in nodes(path) | n.id] as chain
        
        // Unifica resultados
        WITH CASE 
            WHEN p1 IS NOT NULL THEN p1
            ELSE p2 
        END as p,
        CASE
            WHEN p1 IS NOT NULL THEN m1.relevancia
            ELSE m2.relevancia * 0.8  // Penaliza resultados indiretos
        END as relevance,
        CASE
            WHEN p1 IS NOT NULL THEN c.id
            ELSE related.id
        END as matched,
        CASE
            WHEN p1 IS NOT NULL THEN 'direct'
            ELSE 'semantic_chain'
        END as search_type,
        CASE
            WHEN size(rels) > 0 THEN type(rels[0])
            ELSE null
        END as rel_type,
        CASE
            WHEN size(rels) > 0 THEN rels[0].explicacao
            ELSE null
        END as explanation,
        chain
        
        WHERE p IS NOT NULL
        
        RETURN DISTINCT 
            p.ontologyId as doc_id,
            p.titulo as titulo,
            matched,
            search_type,
            relevance,
            rel_type,
            explanation,
            chain
        ORDER BY relevance DESC
        LIMIT $limit
        """
        
        result = self.engine.query(query, {'conceito': conceito, 'limit': limit})
        
        return [
            SemanticSearchResult(
                document_id=r['doc_id'],
                titulo=r['titulo'],
                matched_concept=r['matched'],
                search_type=r['search_type'],
                relevance=r['relevance'] or 0.5,
                semantic_chain=r['chain'],
                relation_type=r['rel_type'],
                explanation=r['explanation']
            )
            for r in result
        ]
    
    # =========================================================================
    # Search by Relation Type
    # =========================================================================
    
    def search_by_relation_type(
        self,
        conceito: str,
        relation_type: str,
        direction: str = 'incoming',  # 'incoming', 'outgoing', 'both'
        limit: int = 50
    ) -> List[SemanticSearchResult]:
        """
        Busca documentos via tipo específico de relacionamento.
        
        Args:
            conceito: Conceito alvo
            relation_type: Tipo de relacionamento (ex: 'HIERARQUIA', 'APLICACAO')
            direction: Direção do relacionamento
            limit: Limite
        
        Returns:
            Lista de SemanticSearchResult
        """
        if direction == 'incoming':
            rel_pattern = f"-[r:{relation_type}]->"
        elif direction == 'outgoing':
            rel_pattern = f"<-[r:{relation_type}]-"
        else:  # both
            rel_pattern = f"-[r:{relation_type}]-"
        
        query = f"""
        MATCH (c:Conceito {{id: $conceito}})
        MATCH (related:Conceito){rel_pattern}(c)
        MATCH (p:Producao)-[m:MENCIONA]->(related)
        RETURN DISTINCT
            p.ontologyId as doc_id,
            p.titulo as titulo,
            related.id as matched,
            r.confianca as confidence,
            r.explicacao as explanation,
            m.relevancia as relevance
        ORDER BY r.confianca DESC, m.relevancia DESC
        LIMIT $limit
        """
        
        result = self.engine.query(query, {'conceito': conceito, 'limit': limit})
        
        return [
            SemanticSearchResult(
                document_id=r['doc_id'],
                titulo=r['titulo'],
                matched_concept=r['matched'],
                search_type=f'relation_{relation_type.lower()}',
                relevance=(r['confidence'] or 0.5) * (r['relevance'] or 1.0),
                relation_type=relation_type,
                explanation=r['explanation']
            )
            for r in result
        ]
    
    # =========================================================================
    # Exploration
    # =========================================================================
    
    def get_related_concepts(
        self,
        conceito: str,
        limit: int = 20
    ) -> List[Dict[str, Any]]:
        """
        Retorna conceitos relacionados com seus tipos de relacionamento.
        
        Args:
            conceito: Conceito origem
            limit: Limite
        
        Returns:
            Lista de dicts com: conceito, tipo_relacao, explicacao, confianca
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
        
        Returns:
            Dict com 'nodes' e 'edges' para visualização
        """
        query = f"""
        MATCH path = (c:Conceito {{id: $conceito}})-[r*1..{depth}]-(other:Conceito)
        WHERE ALL(rel in relationships(path) 
                  WHERE type(rel) <> 'MENCIONA' 
                    AND type(rel) <> 'PERTENCE_A'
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
