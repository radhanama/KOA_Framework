"""Semantic Unpacking — LLM-based concept and relation extraction."""

import os
import logging
from pathlib import Path

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.job import Job

logger = logging.getLogger(__name__)


class SemanticUnpackingJob(Job):
    """
    Semantic Unpacking — LLM-based semantic extraction.

    Accepts any LLM with .generate_content(prompt) → response.text
    (e.g. OllamaModel, genai.GenerativeModel).

    Based on new_notebooks/5_KOA_Semantic_Unpacking.ipynb

    Reads a free-text file (competency questions / information needs),
    calls the LLM to extract a canonical JSON with concepts, entities,
    relations, constraints, taxonomies, decision_rules, question_frames.
    Then normalises (stable IDs, dedup) and exports:
        - koa_semantic_requirements_extracted.json
        - koa_semantic_requirements.yml  (rich YAML with all types)
        - koa_semantic_requirements.pl   (Prolog facts for grounding)

    Expects in Box:
        - competency_questions_file: Path to free-text file
        - output_dir: Directory to save outputs
        - llm_model: (optional) Pre-configured model object with .generate_content()
        - gemini_model: (optional, legacy) Model name string for Gemini fallback
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that the competency questions file exists."""
        questions_file_path = getattr(box, "competency_questions_file", None)
        if not questions_file_path or not os.path.isfile(questions_file_path):
            logger.warning("No competency questions file found.")
            return False
        return True

    def execute(self, box: Box) -> Box:
        """Extract semantic concepts from competency questions."""
        # Get pre-configured model from Box if available
        llm_model = getattr(box, "llm_model", None)
        model_type = type(llm_model).__name__ if llm_model else "Gemini (legacy)"
        logger.info(f"=== Semantic Unpacking ({model_type}) ===")

        from koa_framework.pipelines.semantic_extraction import run_semantic_unpacking

        # Only configure Gemini API if no external model provided
        if llm_model is None:
            self._configure_gemini_api(box)

        extraction_config = self._read_extraction_config(box)
        extraction_config["model"] = llm_model  # pass through (None = Gemini fallback)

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
        """Configure the Gemini API key from environment (legacy fallback only)."""
        try:
            import google.generativeai as genai
        except ImportError:
            return  # Gemini not installed — using Ollama
        api_key_env_var = box.artifacts.get(
            "gemini_api_key_env",
            getattr(box, "gemini_api_key_env", "GOOGLE_API_KEY"),
        )
        api_key = os.environ.get(api_key_env_var, "")
        if api_key:
            genai.configure(api_key=api_key)

    @staticmethod
    def _read_extraction_config(box: Box) -> dict:
        """Read semantic extraction configuration from the Box."""
        model_name = box.artifacts.get("llm_model_name")
        if model_name is None:
            model_name = getattr(box, "llm_model_name", None)
        if model_name is None:
            model_name = box.artifacts.get("gemini_model", getattr(box, "gemini_model", "gemini-2.0-flash-lite"))

        return {
            "model_name": model_name,
            "language": box.artifacts.get("language", getattr(box, "language", "pt")),
            "domain": box.artifacts.get("domain", getattr(box, "domain", "general")),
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
        logger.info("Semantic unpacking complete:")
        logger.info(f"  JSON:   {Path(extraction_result['json']).name}")
        logger.info(f"  YAML:   {Path(extraction_result['yaml']).name}")
        logger.info(f"  Prolog: {Path(extraction_result['prolog']).name}")
