"""Semantic Ground Bootstrapping — deterministic lexical bridge."""

import os
import logging
from pathlib import Path
from typing import Optional, List

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)


class SemanticBridgeJob(Job):
    """
    Semantic Ground Bootstrapping — deterministic lexical bridge

    Based on new_notebooks/6_KOA_Semantic_Ground_Bootstrapping.ipynb

    Reads the semantic requirements Prolog file (output of semantic unpacking) and
    each knowledge model (output of guided/grounded onboarding), then builds a
    deterministic lexical bridge: intent→clause, question→clause,
    concept→clause scoring with Prolog utility rules.

    Generates one KOA_semantic_ground_{model_id}.pl per model,
    and a combined KOA_semantic_bridge.ttl (kept for backward compat).

    Expects in Box:
        - artifacts['semantic_requirements_prolog']: Path to requirements .pl
        - artifacts['grounded_models'] or artifacts['guided_models']: List of .pl paths
        - output_dir: Directory to save outputs
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that semantic requirements and contract models exist."""
        requirements_prolog_path = self._resolve_requirements_prolog_path(box)
        if requirements_prolog_path is None:
            if self._has_legacy_requirements_yaml(box):
                return True
            logger.warning("No semantic requirements Prolog file from semantic unpacking.")
            return False

        contract_model_paths = self._find_knowledge_models(box)
        if not contract_model_paths:
            logger.warning("No knowledge models found (guided or grounded).")
            return False

        return True

    def execute(self, box: Box) -> Box:
        """Build semantic ground bridge files."""
        logger.info("=== Semantic Ground Bootstrapping ===")

        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        requirements_prolog_path = self._resolve_requirements_prolog_path(box)
        if requirements_prolog_path is None:
            return self._execute_legacy_ttl_fallback(box, output_dir)

        contract_model_paths = self._find_knowledge_models(box)
        existing_contract_paths = self._existing_paths(contract_model_paths)

        logger.info(f"  Requirements: {Path(requirements_prolog_path).name}")
        logger.info(f"  Knowledge models: {len(existing_contract_paths)}")

        generated_ground_files = self._run_semantic_grounding(
            requirements_prolog_path, existing_contract_paths, str(output_dir),
        )

        self._store_results_in_box(box, generated_ground_files)
        logger.info(f"Semantic bridge complete: {len(generated_ground_files)} ground files generated")
        return box

    @staticmethod
    def _resolve_requirements_prolog_path(box: Box) -> Optional[str]:
        """Return semantic requirements .pl path when present and valid."""
        requirements_prolog_path = box.artifacts.get("semantic_requirements_prolog")
        if requirements_prolog_path and os.path.isfile(requirements_prolog_path):
            return requirements_prolog_path
        return None

    @staticmethod
    def _has_legacy_requirements_yaml(box: Box) -> bool:
        """Return True when legacy YAML requirements file is available."""
        semantic_yaml_path = getattr(box, "semantic_requirements_file", None)
        return bool(semantic_yaml_path and os.path.isfile(semantic_yaml_path))

    @staticmethod
    def _existing_paths(paths: List[str]) -> List[str]:
        """Filter paths list to only existing filesystem entries."""
        return [path for path in paths if os.path.isfile(path)]

    # ── Knowledge model discovery ──────────────────────────────────────────

    @staticmethod
    def _find_knowledge_models(box: Box) -> list:
        """Find knowledge models, preferring grounded over guided."""
        # Try multiple artifact keys in priority order
        priority_keys = box.artifacts.get(
            "semantic_bridge_model_keys",
            ["grounded_models", "ufo_models", "guided_models"],
        )
        for key in priority_keys:
            models = box.artifacts.get(key, [])
            if models:
                if key == "guided_models":
                    logger.info("Using guided models (no grounded models).")
                return models
        return []

    # ── Semantic grounding ───────────────────────────────────────────────

    @staticmethod
    def _run_semantic_grounding(
        requirements_prolog_path: str,
        model_paths: list,
        output_dir: str,
    ) -> list:
        """Run the deterministic semantic grounding pipeline."""
        from koa_framework.pipelines.semantic_bridge import run_semantic_ground
        return run_semantic_ground(
            requirements_pl_path=requirements_prolog_path,
            model_pl_paths=model_paths,
            output_dir=output_dir,
        )

    @staticmethod
    def _store_results_in_box(box: Box, generated_ground_files: list):
        """Store generated ground files in the Box."""
        box.artifacts["semantic_bridge_files"] = generated_ground_files
        box.artifacts["semantic_bridge_completed"] = True
        if generated_ground_files:
            box.semantic_bridge_file = generated_ground_files[0]

    # ── Legacy TTL fallback ──────────────────────────────────────────────

    def _execute_legacy_ttl_fallback(self, box: Box, output_dir: Path) -> Box:
        """Fallback: generate simple TTL bridge from YAML (old behavior)."""
        logger.info("No requirements .pl; falling back to legacy TTL bridge.")
        bridge_content = _build_legacy_ttl_bridge(box)
        bridge_file_path = output_dir / "KOA_semantic_bridge.ttl"
        bridge_file_path.write_text(bridge_content, encoding="utf-8")

        box.semantic_bridge_file = str(bridge_file_path)
        box.artifacts["semantic_bridge_completed"] = True
        logger.info(f"Legacy bridge: {bridge_file_path.name}")
        return box


# ── Legacy TTL helpers ───────────────────────────────────────────────────

TTL_PREFIXES = [
    "@prefix : <http://koa.framework/bridge#> .",
    "@prefix koa: <http://koa.framework/ontology#> .",
    "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
    "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
    "",
    "# Semantic Bridge - Legacy fallback (simple TTL)",
    "",
]


def _build_legacy_ttl_bridge(box: Box) -> str:
    """Build a simple TTL bridge from the YAML requirements file."""
    import yaml

    lines = list(TTL_PREFIXES)

    requirements_yaml_path = getattr(box, "semantic_requirements_file", None)
    if not requirements_yaml_path or not os.path.isfile(requirements_yaml_path):
        return "\n".join(lines)

    with open(requirements_yaml_path, "r", encoding="utf-8") as yaml_file:
        requirements = yaml.safe_load(yaml_file)

    questions = _extract_questions_from_requirements(requirements)

    for index, question in enumerate(questions, 1):
        question_id, question_text = _parse_question_entry(question, index)
        if question_text.strip():
            lines.append(f":{question_id} a :CompetencyQuestion ;")
            lines.append(f'    rdfs:label "{question_text.strip()}" .')
            lines.append("")

    return "\n".join(lines)


def _extract_questions_from_requirements(requirements: dict) -> list:
    """Extract competency questions from requirements dict (old or new format)."""
    questions = requirements.get("competency_questions", [])
    if not questions:
        questions = requirements.get("question_frames", [])
    return questions


def _parse_question_entry(question_entry, fallback_index: int) -> tuple:
    """Parse a question entry (string or dict) into (id, text) tuple."""
    if isinstance(question_entry, str):
        return f"q{fallback_index}", question_entry
    question_id = question_entry.get("id", f"q{fallback_index}")
    question_text = (
        question_entry.get("question")
        or question_entry.get("text")
        or question_entry.get("label")
        or ""
    )
    return question_id, question_text
