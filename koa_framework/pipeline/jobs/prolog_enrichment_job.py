"""PrologEnrichmentJob — generate a Prolog knowledge base from Neo4j."""

import logging
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import BaseUnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager

logger = logging.getLogger(__name__)

DEFAULT_PROLOG_OUTPUT_PATH = "output/prolog/knowledge_base.pl"
DEFAULT_BATCH_SIZE = 50


class PrologEnrichmentJob(Job):
    """
    Generate a Prolog knowledge base from the Neo4j graph.

    Expects in Box:
        - neo4j_driver:           Neo4j driver instance
        - enricher (optional):    domain-specific enricher
        - batch_size (optional):  batch size (default 50)
        - prolog_output_path (optional): output file path
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Return *True* when a Neo4j driver is available."""
        return "neo4j_driver" in box.artifacts

    def execute(self, box: Box) -> Box:
        """Run the Prolog KB generation pipeline."""
        logger.info("=== Geração de Ontologia Prolog ===")

        neo4j_driver = box.artifacts["neo4j_driver"]
        enricher = self._get_or_create_enricher(box)
        batch_size = box.artifacts.get("batch_size", DEFAULT_BATCH_SIZE)
        output_path = self._resolve_output_path(box)

        self._validate_enricher_capability(enricher, "run_prolog_generation")

        logger.info("🔧 Usando enricher: %s", type(enricher).__name__)

        documents_processed = enricher.run_prolog_generation(
            driver=neo4j_driver,
            batch_size=batch_size,
            output_path=str(output_path),
        )

        logger.info("✓ %d documentos processados", documents_processed)
        logger.info("✓ Arquivo Prolog salvo em: %s", output_path)

        box.artifacts["prolog_documents_processed"] = documents_processed
        box.artifacts["prolog_output_file"] = str(output_path)
        return box

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _get_or_create_enricher(box: Box) -> BaseUnifiedEnricher:
        """Return the enricher from the box, or a generic fallback."""
        enricher = box.artifacts.get("enricher")
        if enricher is not None:
            return enricher

        logger.info("⚠️  Nenhum enricher fornecido, usando BaseUnifiedEnricher genérico")
        logger.info("⚠️  Para domínio acadêmico, use AcademicUnifiedEnricher")
        return BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())

    @staticmethod
    def _resolve_output_path(box: Box) -> Path:
        """Resolve and create the output directory for the Prolog file."""
        raw_path = box.artifacts.get("prolog_output_path", DEFAULT_PROLOG_OUTPUT_PATH)
        output_path = Path(raw_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        return output_path

    @staticmethod
    def _validate_enricher_capability(enricher, method_name: str) -> None:
        """Raise if the enricher lacks the required method."""
        if not hasattr(enricher, method_name):
            raise AttributeError(
                f"Enricher {type(enricher).__name__} must implement {method_name}()"
            )
