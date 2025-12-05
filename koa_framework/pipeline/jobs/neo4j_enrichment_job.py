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
    
    Aceita qualquer enricher que implemente run_neo4j_semantic_graph().
    Para uso acadêmico, use AcademicUnifiedEnricher do QuemPUC.
    """
    
    def __init__(self, enricher=None, batch_size: int = None, limit: int = None):
        """
        Args:
            enricher: Enricher instance (deve ter run_neo4j_semantic_graph())
                     Se None, usa BaseUnifiedEnricher (genérico)
            batch_size: Tamanho dos batches para descoberta semântica (None = usa config)
            limit: Limite de documentos a processar (None = usa config ou todas)
        """
        self.enricher = enricher
        self.batch_size = batch_size or KOAConfig.get_neo4j_batch_size()
        self.limit = limit if limit is not None else KOAConfig.get_neo4j_limit()
    
    def validate(self, box: Box) -> bool:
        """Valida se há driver Neo4j disponível no box."""
        return 'neo4j_driver' in box.artifacts
    
    def execute(self, box: Box) -> Box:
        """Executa a construção do grafo semântico."""
        logger.info("=== Construção de Grafo Semântico no Neo4j ===")
        
        driver = box.artifacts['neo4j_driver']
        
        # Usar enricher fornecido ou criar um genérico
        if self.enricher is None:
            logger.info("⚠️  Nenhum enricher fornecido, usando BaseUnifiedEnricher genérico")
            logger.info("⚠️  Para domínio acadêmico, use AcademicUnifiedEnricher")
            self.enricher = BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        # Executar enriquecimento Neo4j
        logger.info(f"🔧 Usando enricher: {type(self.enricher).__name__}")
        
        if not hasattr(self.enricher, 'run_neo4j_semantic_graph'):
            raise AttributeError(
                f"Enricher {type(self.enricher).__name__} must implement run_neo4j_semantic_graph()"
            )
        
        documents_processed = self.enricher.run_neo4j_semantic_graph(
            driver=driver,
            batch_size=self.batch_size,
            limit=self.limit
        )
        
        logger.info(f"✓ {documents_processed} documentos processados")
        
        box.artifacts['neo4j_documents_processed'] = documents_processed
        return box
