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
    Job para geração de base de conhecimento Prolog.
    
    Extrai do Box:
    - neo4j_driver: Driver Neo4j
    - enricher (opcional): Enricher específico do domínio
    - batch_size (opcional): Tamanho dos batches (padrão: 50)
    - output_path (opcional): Caminho do arquivo Prolog (padrão: output/prolog/knowledge_base.pl)
    """
    
    def __init__(self):
        """Inicializa job sem parâmetros (tudo vem do Box)."""
        pass
    
    def validate(self, box: Box) -> bool:
        """Valida se há driver Neo4j disponível no box."""
        return 'neo4j_driver' in box.artifacts
    
    def execute(self, box: Box) -> Box:
        """Executa a geração de ontologia Prolog."""
        logger.info("=== Geração de Ontologia Prolog ===")
        
        # Extrair do Box
        driver = box.artifacts['neo4j_driver']
        enricher = box.artifacts.get('enricher')
        batch_size = box.artifacts.get('batch_size', 50)
        output_path = box.artifacts.get('prolog_output_path', 'output/prolog/knowledge_base.pl')
        
        # Converter para Path
        from pathlib import Path
        output_path = Path(output_path)
        
        # Criar diretório de saída se não existir
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Usar enricher fornecido ou criar um genérico
        if enricher is None:
            logger.info("⚠️  Nenhum enricher fornecido, usando BaseUnifiedEnricher genérico")
            logger.info("⚠️  Para domínio acadêmico, use AcademicUnifiedEnricher")
            enricher = BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())
        
        logger.info(f"🔧 Usando enricher: {type(enricher).__name__}")
        
        if not hasattr(enricher, 'run_prolog_generation'):
            raise AttributeError(
                f"Enricher {type(enricher).__name__} must implement run_prolog_generation()"
            )
        
        # Executar geração Prolog
        documents_processed = enricher.run_prolog_generation(
            driver=driver,
            batch_size=batch_size,
            output_path=str(output_path)
        )
        
        logger.info(f"✓ {documents_processed} documentos processados")
        logger.info(f"✓ Arquivo Prolog salvo em: {output_path}")
        
        box.artifacts['prolog_documents_processed'] = documents_processed
        box.artifacts['prolog_output_file'] = str(output_path)
        return box
