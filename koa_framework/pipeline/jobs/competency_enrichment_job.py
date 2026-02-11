"""CompetencyEnrichmentJob — enrich the graph using competency questions."""

import logging

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph import BaseUnifiedEnricher, Neo4jEngine
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager

logger = logging.getLogger(__name__)


class CompetencyEnrichmentJob(Job):
    """
    Enrich the Neo4j graph by processing competency questions with an LLM.

    Expects in Box:
        - neo4j_driver:                Neo4j driver instance
        - questions_path (optional):   path to competency questions file
        - enricher_class (optional):   custom enricher class
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Return *True* when a Neo4j driver is available."""
        return "neo4j_driver" in box.artifacts

    def execute(self, box: Box) -> Box:
        """Run competency-question enrichment on the graph."""
        logger.info("=== Competency Question Enrichment ===")

        neo4j_driver = box.artifacts["neo4j_driver"]
        questions_path = box.artifacts.get("questions_path")
        enricher_class = box.artifacts.get("enricher_class")

        neo4j_engine = self._create_neo4j_engine(neo4j_driver)
        unified_enricher = self._create_unified_enricher()

        self._log_enricher_choice(enricher_class)

        enrichment_stats, competency_enricher = unified_enricher.run_competency_enrichment(
            engine=neo4j_engine,
            questions_path=questions_path,
            enricher_class=enricher_class,
        )

        self._log_enrichment_results(enrichment_stats)
        self._print_detailed_statistics(competency_enricher)
        self._close_engine(neo4j_engine)

        box.artifacts["competency_relations_created"] = enrichment_stats.get("relations_created", 0)
        box.artifacts["competency_stats"] = enrichment_stats
        return box

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    def _create_neo4j_engine(neo4j_driver) -> Neo4jEngine:
        """Wrap the raw driver in a KOA Neo4jEngine."""
        logger.info("🔌 Conectando via KOA Neo4jEngine...")
        return Neo4jEngine(driver=neo4j_driver)

    @staticmethod
    def _create_unified_enricher() -> BaseUnifiedEnricher:
        """Create a BaseUnifiedEnricher with default config."""
        logger.info("🔧 Inicializando UnifiedEnricher...")
        return BaseUnifiedEnricher(config=KOAConfig(), prompt_manager=PromptManager())

    @staticmethod
    def _log_enricher_choice(enricher_class) -> None:
        """Log which enricher class is being used."""
        if enricher_class:
            logger.info("🔧 Usando enricher: %s", enricher_class.__name__)
        else:
            logger.info("⚠️  Nenhum enricher_class fornecido, usando BaseCompetencyEnricher")
            logger.info("⚠️  Para domínio acadêmico, passe AcademicCompetencyEnricher")

    @staticmethod
    def _log_enrichment_results(enrichment_stats: dict) -> None:
        """Log the summary statistics from the enrichment run."""
        logger.info("✓ Competency Enrichment concluído:")
        logger.info(
            "  - Produções processadas: %d",
            enrichment_stats.get("productions_processed", 0),
        )
        logger.info(
            "  - Relações descobertas: %d",
            enrichment_stats.get("relations_discovered", 0),
        )
        logger.info(
            "  - Relações criadas: %d",
            enrichment_stats.get("relations_created", 0),
        )

    @staticmethod
    def _print_detailed_statistics(competency_enricher) -> None:
        """Print detailed statistics if the enricher supports it."""
        try:
            if hasattr(competency_enricher, "print_statistics"):
                competency_enricher.print_statistics()
        except Exception:
            pass

    @staticmethod
    def _close_engine(neo4j_engine: Neo4jEngine) -> None:
        """Safely close the Neo4j engine."""
        try:
            neo4j_engine.close()
        except Exception:
            pass
