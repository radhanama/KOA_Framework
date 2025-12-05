"""Job para geração de ontologia Prolog."""

from pathlib import Path
from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import BaseUnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager
import logging

logger = logging.getLogger(__name__)


class PrologEnrichmentJob(Job):
    """
    Job para geração de arquivos Prolog.
    
    Aceita qualquer enricher que implemente run_prolog_generation().
    Para uso acadêmico, use AcademicUnifiedEnricher do QuemPUC.
    """
    
    def __init__(self, enricher=None, batch_size: int = 50, output_path: str = "prolog_kb/semantic_complete.pl"):
        """
        Args:
            enricher: Enricher instance (deve ter run_prolog_generation())
                     Se None, usa BaseUnifiedEnricher (genérico)
            batch_size: Tamanho dos batches para processamento
            output_path: Caminho para salvar o arquivo Prolog
        """
        self.enricher = enricher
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
        
        # Usar enricher fornecido ou criar um genérico
        if self.enricher is None:
            logger.info("⚠️  Nenhum enricher fornecido, usando BaseUnifiedEnricher genérico")
            logger.info("⚠️  Para domínio acadêmico, use AcademicUnifiedEnricher")
            self.enricher = BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        logger.info(f"🔧 Usando enricher: {type(self.enricher).__name__}")
        
        if not hasattr(self.enricher, 'run_prolog_generation'):
            raise AttributeError(
                f"Enricher {type(self.enricher).__name__} must implement run_prolog_generation()"
            )
        
        # Executar geração Prolog
        documents_processed = self.enricher.run_prolog_generation(
            driver=driver,
            batch_size=self.batch_size,
            output_path=str(self.output_path)
        )
        
        logger.info(f"✓ {documents_processed} documentos processados")
        logger.info(f"✓ Arquivo Prolog salvo em: {self.output_path}")
        
        box.artifacts['prolog_documents_processed'] = documents_processed
        box.artifacts['prolog_output_file'] = str(self.output_path)
        return box
