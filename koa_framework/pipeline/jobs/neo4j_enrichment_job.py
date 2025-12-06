"""Job para enriquecimento semântico do grafo Neo4j."""

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import BaseUnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager
import logging

logger = logging.getLogger(__name__)


class Neo4jEnrichmentJob(Job):
    """
    Job para construção de grafo semântico no Neo4j.
    
    Extrai do Box:
    - neo4j_driver: Driver Neo4j
    - enricher (opcional): Enricher específico do domínio
    - batch_size (opcional): Tamanho dos batches
    - limit (opcional): Limite de documentos
    """
    
    def __init__(self):
        """Inicializa job sem parâmetros (tudo vem do Box)."""
        pass
    
    def validate(self, box: Box) -> bool:
        """Valida se há driver Neo4j disponível no box."""
        return 'neo4j_driver' in box.artifacts
    
    def execute(self, box: Box) -> Box:
        """Executa a construção do grafo semântico."""
        logger.info("=== Construção de Grafo Semântico no Neo4j ===")
        
        # Extrair do Box
        driver = box.artifacts['neo4j_driver']
        enricher = box.artifacts.get('enricher')
        batch_size = box.artifacts.get('batch_size') or KOAConfig.get_neo4j_batch_size()
        limit = box.artifacts.get('limit')
        if limit is None:
            limit = KOAConfig.get_neo4j_limit()
        
        # Usar enricher fornecido ou criar um genérico
        if enricher is None:
            logger.info("⚠️  Nenhum enricher fornecido, usando BaseUnifiedEnricher genérico")
            logger.info("⚠️  Para domínio acadêmico, use AcademicUnifiedEnricher")
            enricher = BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        # Executar enriquecimento Neo4j
        logger.info(f"🔧 Usando enricher: {type(enricher).__name__}")
        
        if not hasattr(enricher, 'run_neo4j_semantic_graph'):
            raise AttributeError(
                f"Enricher {type(enricher).__name__} must implement run_neo4j_semantic_graph()"
            )
        
        documents_processed = enricher.run_neo4j_semantic_graph(
            driver=driver,
            batch_size=batch_size,
            limit=limit
        )
        
        logger.info(f"✓ {documents_processed} documentos processados")
        
        box.artifacts['neo4j_documents_processed'] = documents_processed
        return box
