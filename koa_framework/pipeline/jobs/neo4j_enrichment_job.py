"""Neo4jEnrichmentJob — build a semantic graph in Neo4j."""

import logging

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import BaseUnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager

logger = logging.getLogger(__name__)


class Neo4jEnrichmentJob(Job):
    """
    Build a semantic graph in Neo4j by enriching document nodes.

    Expects in Box:
        - neo4j_driver:        Neo4j driver instance
        - enricher (optional): domain-specific enricher
        - batch_size (optional): batch size
        - limit (optional):    document limit
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Return *True* when a Neo4j driver is available."""
        return "neo4j_driver" in box.artifacts

    def execute(self, box: Box) -> Box:
        """Run the semantic graph construction pipeline."""
        logger.info("=== Construção de Grafo Semântico no Neo4j ===")

        neo4j_driver = box.artifacts["neo4j_driver"]
        enricher = self._get_or_create_enricher(box)
        batch_size = self._resolve_batch_size(box)
        document_limit = self._resolve_document_limit(box)

        self._validate_enricher_capability(enricher, "run_neo4j_semantic_graph")

        logger.info("🔧 Usando enricher: %s", type(enricher).__name__)

        documents_processed = enricher.run_neo4j_semantic_graph(
            driver=neo4j_driver,
            batch_size=batch_size,
            limit=document_limit,
        )

        logger.info("✓ %d documentos processados", documents_processed)

        box.artifacts["neo4j_documents_processed"] = documents_processed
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
    def _resolve_batch_size(box: Box) -> int:
        """Return the batch size from the box or from global config."""
        return box.artifacts.get("batch_size") or KOAConfig.get_neo4j_batch_size()

    @staticmethod
    def _resolve_document_limit(box: Box):
        """Return the document limit from the box or from global config."""
        limit = box.artifacts.get("limit")
        if limit is None:
            limit = KOAConfig.get_neo4j_limit()
        return limit

    @staticmethod
    def _validate_enricher_capability(enricher, method_name: str) -> None:
        """Raise if the enricher lacks the required method."""
        if not hasattr(enricher, method_name):
            raise AttributeError(
                f"Enricher {type(enricher).__name__} must implement {method_name}()"
            )
