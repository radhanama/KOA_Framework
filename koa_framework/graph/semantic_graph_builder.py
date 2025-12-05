"""
Semantic Graph Builder - Base class for building semantic ontologies in Neo4j using LLM.

This is a generic base class. Domain-specific implementations should:
1. Inherit from BaseSemanticGraphBuilder
2. Implement abstract methods for document/node handling
3. Define domain-specific properties and relationships

Use KOAConfig for domain customization.
"""

from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from abc import ABC, abstractmethod
import json
import logging
from pathlib import Path

from .neo4j_engine import Neo4jEngine, normalize_relationship_type
from koa_framework.config import KOAConfig


logger = logging.getLogger(__name__)


@dataclass
class SemanticRelation:
    """Relacionamento semântico descoberto pelo LLM."""
    tipo: str
    origem: str
    destino: str
    explicacao: str
    confianca: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'tipo': self.tipo,
            'origem': self.origem,
            'destino': self.destino,
            'explicacao': self.explicacao,
            'confianca': self.confianca
        }


class BaseSemanticGraphBuilder(ABC):
    """
    Base class for building semantic ontologies in Neo4j using LLM.
    
    Flow:
    1. Extract concepts from documents/nodes
    2. LLM discovers relationships between concepts
    3. Store in Neo4j as semantic graph
    
    Relationship types are discovered FREELY by LLM,
    not limited to predefined categories.
    
    Subclasses must implement:
    - _create_domain_indexes(): Create domain-specific indexes
    - add_document(): Add document with domain-specific properties
    
    Example:
        ```python
        class AcademicGraphBuilder(BaseSemanticGraphBuilder):
            def _create_domain_indexes(self):
                self.engine.create_index("Producao", "ontologyId")
            
            def add_document(self, doc_id, titulo, conceitos, **kwargs):
                # Domain-specific implementation
                ...
        ```
    """
    
    def __init__(
        self,
        engine: Optional[Neo4jEngine] = None,
        llm_discover_func: Optional[Callable] = None,
        batch_size: int = 30
    ):
        """
        Inicializa builder.
        
        Args:
            engine: Neo4jEngine (cria novo se None)
            llm_discover_func: Função que recebe lista de conceitos e retorna relacionamentos
                               Signature: func(List[str]) -> List[Dict]
            batch_size: Tamanho do batch para descoberta de relacionamentos
        """
        self.engine = engine or Neo4jEngine()
        self.llm_discover_func = llm_discover_func
        self.batch_size = batch_size
        
        # Cria índices
        self._create_indexes()
    
    def _create_indexes(self):
        """Creates necessary indexes (generic + domain-specific)."""
        try:
            # Generic indexes
            self.engine.create_constraint("Conceito", "id", "UNIQUE")
            self.engine.create_index("Conceito", "nome")
            logger.info("Generic indexes created")
            
            # Domain-specific indexes
            self._create_domain_indexes()
        except Exception as e:
            logger.warning(f"Could not create indexes: {e}")
    
    @abstractmethod
    def _create_domain_indexes(self):
        """Creates domain-specific indexes. Must be implemented by subclasses."""
        pass
    
    # =========================================================================
    # Document/Concept Management
    # =========================================================================
    
    def add_concept(
        self,
        concept_id: str,
        nome: Optional[str] = None,
        frequencia: int = 1,
        area_conhecimento: Optional[str] = None
    ):
        """
        Adiciona conceito ao grafo.
        
        Args:
            concept_id: ID único do conceito (normalizado)
            nome: Nome legível
            frequencia: Frequência de aparição
            area_conhecimento: Área de conhecimento (opcional)
        """
        props = {
            'id': concept_id,
            'nome': nome or concept_id.replace('_', ' ').title(),
            'frequencia': frequencia
        }
        
        self.engine.create_node("Conceito", props, merge=True)
        
        # Relaciona com área se fornecida
        if area_conhecimento:
            self.engine.create_node("AreaConhecimento", {'id': area_conhecimento}, merge=True)
            self.engine.create_relationship(
                "Conceito", "id", concept_id,
                "AreaConhecimento", "id", area_conhecimento,
                "PERTENCE_A",
                merge=True
            )
    
    @abstractmethod
    def add_document(
        self,
        doc_id: str,
        conceitos: List[str],
        **kwargs
    ):
        """
        Adds document and its concepts to the graph.
        
        Domain-specific implementation must:
        1. Create document node with domain properties
        2. Add concepts using add_concept()
        3. Create relationships between document and concepts
        
        Args:
            doc_id: Unique document ID
            conceitos: List of concept IDs
            **kwargs: Domain-specific properties (title, abstract, year, etc.)
        """
        pass
    
    # =========================================================================
    # Semantic Relations Discovery
    # =========================================================================
    
    def discover_relations(
        self,
        conceitos: List[str],
        area_conhecimento: Optional[str] = None
    ) -> List[SemanticRelation]:
        """
        Descobre relacionamentos semânticos entre conceitos usando LLM.
        
        Args:
            conceitos: Lista de IDs de conceitos
            area_conhecimento: Área de conhecimento (contexto para LLM)
        
        Returns:
            Lista de SemanticRelation descobertos
        """
        if not self.llm_discover_func:
            raise ValueError("llm_discover_func not configured")
        
        logger.info(f"Discovering relations for {len(conceitos)} concepts...")
        
        all_relations = []
        
        # Processa em batches
        for i in range(0, len(conceitos), self.batch_size):
            batch = conceitos[i:i + self.batch_size]
            
            logger.info(f"Processing batch {i//self.batch_size + 1} ({len(batch)} concepts)...")
            
            try:
                # Chama LLM para descobrir relacionamentos
                llm_results = self.llm_discover_func(batch, area_conhecimento)
                
                # Converte para SemanticRelation
                for rel_data in llm_results:
                    relation = SemanticRelation(
                        tipo=rel_data.get('tipo', 'RELACIONADO'),
                        origem=rel_data.get('origem'),
                        destino=rel_data.get('destino'),
                        explicacao=rel_data.get('explicacao', ''),
                        confianca=rel_data.get('confianca', 0.5)
                    )
                    all_relations.append(relation)
                
                logger.info(f"Discovered {len(llm_results)} relations in batch")
                
            except Exception as e:
                logger.error(f"Error discovering relations in batch: {e}")
                continue
        
        # Salva relacionamentos no Neo4j
        self._save_relations(all_relations)
        
        logger.info(f"Total relations discovered: {len(all_relations)}")
        return all_relations
    
    def _save_relations(self, relations: List[SemanticRelation]):
        """Salva relacionamentos no Neo4j."""
        saved = 0
        
        for relation in relations:
            try:
                # Normaliza tipo do relacionamento
                tipo_normalizado = normalize_relationship_type(relation.tipo)
                
                # Cria relacionamento com metadata LLM
                self.engine.create_relationship(
                    "Conceito", "id", relation.origem,
                    "Conceito", "id", relation.destino,
                    tipo_normalizado,
                    rel_properties={
                        'explicacao': relation.explicacao,
                        'confianca': relation.confianca,
                        'source': 'llm'  # Marca como gerado por LLM
                    },
                    merge=True
                )
                saved += 1
                
            except Exception as e:
                logger.error(f"Error saving relation {relation.tipo}: {e}")
                continue
        
        logger.info(f"Saved {saved}/{len(relations)} relations to Neo4j")
    
    def discover_relations_by_area(
        self,
        areas: Optional[List[str]] = None,
        limit_per_area: Optional[int] = None
    ) -> Dict[str, List[SemanticRelation]]:
        """
        Descobre relacionamentos agrupados por área de conhecimento.
        
        Args:
            areas: Lista de áreas (busca todas se None)
            limit_per_area: Limite de conceitos por área
        
        Returns:
            Dict {area: [SemanticRelation]}
        """
        if areas is None:
            # Busca todas as áreas
            result = self.engine.query("MATCH (a:AreaConhecimento) RETURN a.id as area")
            areas = [r['area'] for r in result]
        
        all_relations_by_area = {}
        
        for area in areas:
            logger.info(f"Processing area: {area}")
            
            # Busca conceitos da área
            query = f"""
            MATCH (c:Conceito)-[:PERTENCE_A]->(a:AreaConhecimento {{id: $area}})
            RETURN c.id as conceito
            ORDER BY c.frequencia DESC
            {"LIMIT " + str(limit_per_area) if limit_per_area else ""}
            """
            
            result = self.engine.query(query, {'area': area})
            conceitos = [r['conceito'] for r in result]
            
            if conceitos:
                relations = self.discover_relations(conceitos, area_conhecimento=area)
                all_relations_by_area[area] = relations
        
        return all_relations_by_area
    
    # =========================================================================
    # Statistics
    # =========================================================================
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Returns statistics of the semantic ontology.
        
        Returns:
            Dict with detailed statistics
        """
        stats = {}
        
        # Basic counts
        node_label = KOAConfig.get_node_label()
        relation_type = KOAConfig.get_relation_type()
        
        stats['total_conceitos'] = self.engine.get_node_count("Conceito")
        stats['total_documents'] = self.engine.get_node_count(node_label)
        stats['total_areas'] = self.engine.get_node_count("AreaConhecimento")
        stats['total_main_relations'] = self.engine.get_relationship_count(relation_type)
        
        # Discover all semantic relationship types
        query = f"""
        MATCH ()-[r]->()
        WHERE type(r) <> '{relation_type}' AND type(r) <> 'PERTENCE_A'
        RETURN type(r) as tipo, count(r) as total
        ORDER BY total DESC
        LIMIT 20
        """
        
        result = self.engine.query(query)
        stats['top_relation_types'] = [
            {'tipo': r['tipo'], 'total': r['total']}
            for r in result
        ]
        
        # Total semantic relationships
        query_total = f"""
        MATCH ()-[r]->()
        WHERE type(r) <> '{relation_type}' AND type(r) <> 'PERTENCE_A'
        RETURN count(r) as total
        """
        result_total = self.engine.query(query_total)
        stats['total_relacoes_semanticas'] = result_total[0]['total'] if result_total else 0
        
        # Conceitos mais frequentes
        query_freq = """
        MATCH (c:Conceito)
        RETURN c.id as conceito, c.frequencia as freq
        ORDER BY c.frequencia DESC
        LIMIT 10
        """
        result_freq = self.engine.query(query_freq)
        stats['top_conceitos'] = [
            {'conceito': r['conceito'], 'frequencia': r['freq']}
            for r in result_freq
        ]
        
        return stats
    
    def print_statistics(self):
        """Prints formatted statistics."""
        stats = self.get_statistics()
        node_label = KOAConfig.get_node_label()
        relation_type = KOAConfig.get_relation_type()
        
        print("\n" + "="*80)
        print("SEMANTIC ONTOLOGY STATISTICS")
        print("="*80)
        
        print(f"\n📊 Counts:")
        print(f"  - Concepts: {stats['total_conceitos']}")
        print(f"  - Documents ({node_label}): {stats['total_documents']}")
        print(f"  - Knowledge areas: {stats['total_areas']}")
        print(f"  - Main relations ({relation_type}): {stats['total_main_relations']}")
        print(f"  - Semantic relations: {stats['total_relacoes_semanticas']}")
        
        print(f"\n🔗 Top 10 tipos de relacionamentos descobertos:")
        for i, rel in enumerate(stats['top_relation_types'][:10], 1):
            print(f"  {i}. {rel['tipo']}: {rel['total']} relacionamentos")
        
        print(f"\n🏆 Top 10 conceitos mais frequentes:")
        for i, conc in enumerate(stats['top_conceitos'], 1):
            print(f"  {i}. {conc['conceito']}: {conc['frequencia']} menções")
        
        print("="*80 + "\n")
    
    # =========================================================================
    # Utility
    # =========================================================================
    
    def export_to_json(self, filepath: Path) -> None:
        """
        Exporta ontologia para JSON.
        
        Args:
            filepath: Caminho do arquivo JSON
        """
        # Busca conceitos
        conceitos_query = "MATCH (c:Conceito) RETURN c"
        conceitos_result = self.engine.query(conceitos_query)
        
        # Busca relacionamentos
        rels_query = """
        MATCH (c1:Conceito)-[r]->(c2:Conceito)
        WHERE type(r) <> 'PERTENCE_A'
        RETURN c1.id as origem, type(r) as tipo, c2.id as destino, 
               r.explicacao as explicacao, r.confianca as confianca
        """
        rels_result = self.engine.query(rels_query)
        
        export_data = {
            'conceitos': conceitos_result.records,
            'relacionamentos': rels_result.records,
            'statistics': self.get_statistics()
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Ontology exported to {filepath}")
    
    def close(self):
        """Fecha conexão com Neo4j."""
        if hasattr(self, 'engine'):
            self.engine.close()
