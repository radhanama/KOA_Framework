"""Ontology Bootstrapping — extract frozen TBox from gold model (pure Python)."""

import os
import logging
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)


class OntologyBootstrapJob(Job):
    """
    Ontology Bootstrapping — gold model → frozen TBox

    Based on new_notebooks/2_KOA_Ontology_Bootstrapping.ipynb

    This is PURE PYTHON — no LLM calls.
    Takes the first .pl model from onboarding as the "gold standard" and
    extracts a frozen TBox (schema-only Prolog module) with:
    - Predicate signatures
    - Allowed metadata keys
    - Allowed fact types

    Expects in Box:
        - artifacts['onboarding_models']: List of .pl file paths from onboarding
        - output_dir: Directory to save bootstrap file
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that onboarding produced at least one .pl model file."""
        onboarding_model_paths = box.artifacts.get('onboarding_models', [])
        if not onboarding_model_paths:
            logger.warning("No onboarding models found. Bootstrap needs at least one .pl file.")
            return False
        return any(os.path.isfile(model_path) for model_path in onboarding_model_paths)

    def execute(self, box: Box) -> Box:
        """Extract TBox bootstrap from the gold model."""
        logger.info("=== Ontology Bootstrapping ===")

        from koa_framework.pipelines.tbox_bootstrap import generate_ontology_bootstrap

        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        gold_model_path = self._find_gold_model(box.artifacts['onboarding_models'])
        logger.info(f"  Gold model: {Path(gold_model_path).name}")

        bootstrap_filename = "KOA_ontology_bootstrap.pl"
        bootstrap_filepath = output_dir / bootstrap_filename

        tbox_content = generate_ontology_bootstrap(str(gold_model_path), str(bootstrap_filepath))

        box.ontology_bootstrap_file = str(bootstrap_filepath)
        box.artifacts['bootstrap_completed'] = True
        box.artifacts['gold_model'] = str(gold_model_path)

        logger.info(f"  Generated bootstrap: {bootstrap_filename}")
        logger.info(f"  ({len(tbox_content)} chars)")
        return box

    # ── Helpers ──────────────────────────────────────────────────────────

    @staticmethod
    def _find_gold_model(onboarding_model_paths: list) -> Path:
        """Find the first existing .pl model file to use as gold standard."""
        for model_path in onboarding_model_paths:
            if os.path.isfile(model_path):
                return Path(model_path)
        raise FileNotFoundError("No valid onboarding model file found")
