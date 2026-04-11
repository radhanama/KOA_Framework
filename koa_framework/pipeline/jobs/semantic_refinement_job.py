"""SemanticRefinementJob — refine base ontologies with semantic rules."""

import os
import logging

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.semantic_refinement import SemanticRefinementAgent
from koa_framework.persistence.persister import Persister

logger = logging.getLogger(__name__)


class SemanticRefinementJob(Job):
    """
    Refine base ontologies produced by OnboardingJob with semantic rules.

    Two-stage process (from Notebook 1):
        1. OnboardingJob creates base ontologies.
        2. This job applies domain-specific semantic rules to each one.

    Constructor args:
        semantic_rules_file: path to a Prolog file containing semantic rules.
    """

    def __init__(self, semantic_rules_file: str):
        self.semantic_rules_file = semantic_rules_file
        self.refinement_agent = SemanticRefinementAgent()

    # ── Validation ────────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        """Return *True* when a persister and the rules file both exist."""
        has_persister = (
            "persister" in box.artifacts
            and isinstance(box.artifacts["persister"], Persister)
        )
        has_rules = os.path.isfile(self.semantic_rules_file)
        return has_persister and has_rules

    # ── Execution ─────────────────────────────────────────────────────────

    def execute(self, box: Box) -> Box:
        """Apply semantic rules to every base ontology in the persister."""
        logger.info("Executing Semantic Refinement Job...")

        persister = box.artifacts["persister"]
        all_knowledge = persister.load_all()

        if not all_knowledge:
            logger.info("No base ontologies found. Skipping refinement.")
            return box

        semantic_rules = self._read_semantic_rules()
        refined_count = self._refine_all_ontologies(
            all_knowledge, semantic_rules, persister,
        )

        logger.info(f"Refined {refined_count} ontologies with semantic rules.")
        logger.info("Semantic Refinement Job finished.")
        return box

    # ── Helpers ───────────────────────────────────────────────────────────

    def _read_semantic_rules(self) -> str:
        """Read the semantic rules file and return its contents."""
        with open(self.semantic_rules_file, "r", encoding="utf-8") as rules_file:
            return rules_file.read()

    def _refine_all_ontologies(
        self,
        all_knowledge: dict,
        semantic_rules: str,
        persister: Persister,
    ) -> int:
        """Refine every ontology and save the result. Return the count."""
        refined_count = 0
        for document_id, base_content in all_knowledge.items():
            logger.info(f"Refining {document_id}...")
            refined_content = self.refinement_agent.refine(
                base_ontology=base_content,
                semantic_rules=semantic_rules,
            )
            persister.save(f"{document_id}_refined", refined_content)
            refined_count += 1
        return refined_count
