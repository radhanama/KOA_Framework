"""Job para enriquecimento semântico do grafo Neo4j."""

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import UnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager
import logging

logger = logging.getLogger(__name__)


class Neo4jEnrichmentJob(Job):
    """
    Job para construção de grafo semântico no Neo4j usando UnifiedEnricher.
    
    Usa o UnifiedEnricher para:
    1. Adicionar conceitos ao Neo4j
    2. Adicionar documentos (produções)
    3. Descobrir relacionamentos semânticos via LLM
    """
    
    def __init__(self, batch_size: int = None, limit: int = None):
        """
        Args:
            batch_size: Tamanho dos batches para descoberta semântica (None = usa config)
            limit: Limite de produções a processar (None = usa config ou todas)
        """
        self.batch_size = batch_size or KOAConfig.get_neo4j_batch_size()
        self.limit = limit if limit is not None else KOAConfig.get_neo4j_limit()
    
    def validate(self, box: Box) -> bool:
        """Valida se há driver Neo4j disponível no box."""
        return 'neo4j_driver' in box.artifacts
    
    def execute(self, box: Box) -> Box:
        """Executa a construção do grafo semântico."""
        logger.info("=== Construção de Grafo Semântico no Neo4j ===")
        
        driver = box.artifacts['neo4j_driver']
        
        # Usar UnifiedEnricher para executar o fluxo Neo4j
        logger.info("🔧 Inicializando UnifiedEnricher...")
        ue = UnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        # Executar enriquecimento Neo4j
        documents_processed = ue.run_neo4j_semantic_graph(
            driver=driver,
            batch_size=self.batch_size,
            limit=self.limit
        )
        
        logger.info(f"✓ {documents_processed} documentos processados")
        
        box.artifacts['neo4j_documents_processed'] = documents_processed
        return box
