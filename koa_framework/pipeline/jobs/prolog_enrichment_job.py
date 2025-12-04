"""Job para geração de ontologia Prolog."""

from pathlib import Path
from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import UnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager
import logging

logger = logging.getLogger(__name__)


class PrologEnrichmentJob(Job):
    """
    Job para geração de arquivos Prolog via UnifiedEnricher.
    
    Gera ontologia Prolog com relacionamentos semânticos usando LLM.
    """
    
    def __init__(self, batch_size: int = 50, output_path: str = "prolog_kb/semantic_complete.pl"):
        """
        Args:
            batch_size: Tamanho dos batches para processamento
            output_path: Caminho para salvar o arquivo Prolog
        """
        self.batch_size = batch_size
        self.output_path = Path(output_path)
    
    def validate(self, box: Box) -> bool:
        """Valida se há driver Neo4j disponível no box."""
        return 'neo4j_driver' in box.artifacts
    
    def execute(self, box: Box) -> Box:
        """Executa a geração de ontologia Prolog."""
        logger.info("=== Geração de Ontologia Prolog ===")
        
        driver = box.artifacts['neo4j_driver']
        
        # Criar diretório de saída se não existir
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Usar UnifiedEnricher para executar o fluxo Prolog
        logger.info("🔧 Inicializando UnifiedEnricher...")
        ue = UnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        # Executar geração Prolog
        articles_processed = ue.run_prolog_generation(
            driver=driver,
            batch_size=self.batch_size,
            output_path=str(self.output_path)
        )
        
        logger.info(f"✓ {articles_processed} artigos processados")
        logger.info(f"✓ Arquivo Prolog salvo em: {self.output_path}")
        
        box.artifacts['prolog_articles_processed'] = articles_processed
        box.artifacts['prolog_output_file'] = str(self.output_path)
        return box
