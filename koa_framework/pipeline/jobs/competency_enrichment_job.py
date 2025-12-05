"""Job para enriquecimento baseado em competency questions."""

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import BaseUnifiedEnricher, Neo4jEngine
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager
import logging

logger = logging.getLogger(__name__)


class CompetencyEnrichmentJob(Job):
    """
    Job para enriquecimento do grafo usando competency questions.
    
    Processa nós e gera relacionamentos baseados em perguntas
    de competência usando LLM local.
    
    Para domínio acadêmico, passe AcademicCompetencyEnricher como enricher_class.
    """
    
    def __init__(self, questions_path: str = None, enricher_class=None):
        """
        Args:
            questions_path: Caminho para arquivo de competency questions (None = usa config)
            enricher_class: Classe do enricher específico (e.g., AcademicCompetencyEnricher)
        """
        self.questions_path = questions_path
        self.enricher_class = enricher_class
    
    def validate(self, box: Box) -> bool:
        """Valida se há driver Neo4j disponível no box."""
        return 'neo4j_driver' in box.artifacts
    
    def execute(self, box: Box) -> Box:
        """Executa o enriquecimento baseado em competency questions."""
        logger.info("=== Competency Question Enrichment ===")
        
        driver = box.artifacts['neo4j_driver']
        
        # Criar Neo4jEngine do KOA Framework
        logger.info("🔌 Conectando via KOA Neo4jEngine...")
        engine = Neo4jEngine(driver=driver)
        
        # Usar UnifiedEnricher para executar competency enrichment
        logger.info("🔧 Inicializando UnifiedEnricher...")
        ue = BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        if self.enricher_class:
            logger.info(f"🔧 Usando enricher: {self.enricher_class.__name__}")
        else:
            logger.info("⚠️  Nenhum enricher_class fornecido, usando BaseCompetencyEnricher")
            logger.info("⚠️  Para domínio acadêmico, passe AcademicCompetencyEnricher")
        
        # Executar competency enrichment
        stats, enricher = ue.run_competency_enrichment(
            engine=engine,
            questions_path=self.questions_path,
            enricher_class=self.enricher_class
        )
        
        logger.info(f"\n✓ Competency Enrichment concluído:")
        logger.info(f"  - Produções processadas: {stats.get('productions_processed', 0)}")
        logger.info(f"  - Relações descobertas: {stats.get('relations_discovered', 0)}")
        logger.info(f"  - Relações criadas: {stats.get('relations_created', 0)}")
        
        # Estatísticas detalhadas (se disponível)
        try:
            if hasattr(enricher, 'print_statistics'):
                enricher.print_statistics()
        except Exception:
            pass
        
        # Fechar engine
        try:
            engine.close()
        except Exception:
            pass
        
        box.artifacts['competency_relations_created'] = stats.get('relations_created', 0)
        box.artifacts['competency_stats'] = stats
        return box
