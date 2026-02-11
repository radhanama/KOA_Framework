"""Semantic Unpacking — Gemini-based concept and relation extraction."""

import os
import logging
from pathlib import Path

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.job import Job

logger = logging.getLogger(__name__)


class SemanticUnpackingJob(Job):
    """
    Semantic Unpacking — Gemini-based semantic extraction

    Based on new_notebooks/5_KOA_Semantic_Unpacking.ipynb

    Reads a free-text file (competency questions / information needs),
    calls Gemini to extract a canonical JSON with concepts, entities,
    relations, constraints, taxonomies, decision_rules, question_frames.
    Then normalises (stable IDs, dedup) and exports:
        - koa_semantic_requirements_extracted.json
        - koa_semantic_requirements.yml  (rich YAML with all types)
        - koa_semantic_requirements.pl   (Prolog facts for grounding)

    Expects in Box:
        - competency_questions_file: Path to free-text file
        - output_dir: Directory to save outputs
        - gemini_model: Model name (default: gemini-2.0-flash-lite)
        - gemini_api_key_env: Env var name for API key
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that the competency questions file exists."""
        questions_file_path = getattr(box, "competency_questions_file", None)
        if not questions_file_path or not os.path.isfile(questions_file_path):
            print("⚠️  No competency questions file found.")
            return False
        return True

    def execute(self, box: Box) -> Box:
        """Extract semantic concepts from competency questions."""
        print("=== Semantic Unpacking (Gemini) ===")

        from koa_framework.pipelines.semantic_extraction import run_semantic_unpacking
        import google.generativeai as genai

        self._configure_gemini_api(box)

        extraction_config = self._read_extraction_config(box)
        extraction_result = run_semantic_unpacking(
            input_text_path=box.competency_questions_file,
            output_dir=box.output_dir,
            **extraction_config,
        )

        self._store_results_in_box(box, extraction_result)
        self._log_output_summary(extraction_result)
        return box

    # ── Configuration ────────────────────────────────────────────────────

    @staticmethod
    def _configure_gemini_api(box: Box):
        """Configure the Gemini API key from environment."""
        import google.generativeai as genai
        api_key_env_var = getattr(box, "gemini_api_key_env", "GOOGLE_API_KEY")
        api_key = os.environ.get(api_key_env_var, "")
        if api_key:
            genai.configure(api_key=api_key)

    @staticmethod
    def _read_extraction_config(box: Box) -> dict:
        """Read semantic extraction configuration from the Box."""
        return {
            "model_name": getattr(box, "gemini_model", "gemini-2.0-flash-lite"),
            "language": getattr(box, "language", "pt"),
            "domain": getattr(box, "domain", "contracts"),
        }

    # ── Result storage ───────────────────────────────────────────────────

    @staticmethod
    def _store_results_in_box(box: Box, extraction_result: dict):
        """Store the extraction output paths in the Box artifacts."""
        box.semantic_requirements_file = extraction_result["yaml"]
        box.artifacts["semantic_extracted_json"] = extraction_result["json"]
        box.artifacts["semantic_requirements_yaml"] = extraction_result["yaml"]
        box.artifacts["semantic_requirements_prolog"] = extraction_result["prolog"]
        box.artifacts["semantic_unpacking_completed"] = True

    @staticmethod
    def _log_output_summary(extraction_result: dict):
        """Log a summary of the generated output files."""
        print(f"\n✅ Semantic unpacking complete:")
        print(f"    JSON:   {Path(extraction_result['json']).name}")
        print(f"    YAML:   {Path(extraction_result['yaml']).name}")
        print(f"    Prolog: {Path(extraction_result['prolog']).name}")
