"""UFO Onboarding — ontological grounding with Unified Foundational Ontology."""

import os
import re
import time
import logging
import traceback
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)

API_RATE_LIMIT_PAUSE_SECONDS = 2


class UFOOnboardingJob(Job):
    """
    UFO Onboarding — ontological grounding with UFO

    Based on new_notebooks/4_KOA_Onboarding_from_UFO.ipynb

    Maps contract models to UFO (Unified Foundational Ontology) concepts,
    providing deep ontological grounding for legal relations, roles, and obligations.

    Expects in Box:
        - artifacts['guided_models']: Prolog files from guided onboarding
        - ufo_ontology_file: Path to UFO base ontology
        - output_dir: Directory to save UFO-grounded models
        - gemini_model: Model name (default: gemini-2.0-flash-lite)
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that guided onboarding completed and UFO ontology file exists."""
        if not box.artifacts.get('guided_completed'):
            print("⚠️  Guided onboarding not completed. UFO onboarding requires guided models.")
            return False

        if not box.artifacts.get('guided_models'):
            print("⚠️  No models from guided onboarding found.")
            return False

        ufo_ontology_path = getattr(box, 'ufo_ontology_file', None)
        if not ufo_ontology_path or not os.path.isfile(ufo_ontology_path):
            print("⚠️  UFO ontology file not found.")
            return False

        return True

    def execute(self, box: Box) -> Box:
        """Ground contract models with UFO ontology."""
        print("=== UFO Onboarding ===")

        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        llm_model_obj = self._get_llm_model(box)
        guided_model_paths = box.artifacts['guided_models']
        ufo_ontology_path = box.ufo_ontology_file

        model_type = type(llm_model_obj).__name__
        print(f"  🤖 Model: {model_type}")
        print(f"  📖 UFO Ontology: {Path(ufo_ontology_path).name}")
        print(f"  📖 Models to process: {len(guided_model_paths)}")

        ufo_model_paths = self._process_all_models(
            guided_model_paths, ufo_ontology_path, llm_model_obj, output_dir,
        )

        box.artifacts['ufo_models'] = ufo_model_paths
        box.artifacts['ufo_completed'] = True

        print(f"\n✅ UFO onboarding complete: {len(ufo_model_paths)} UFO models generated")
        return box

    # ── LLM setup ────────────────────────────────────────────────────────

    @staticmethod
    def _get_llm_model(box: Box):
        """Get the LLM model: pre-configured from Box, or create Gemini as fallback."""
        # Priority 1: pre-configured model object
        llm_model = getattr(box, 'llm_model', None)
        if llm_model is not None:
            return llm_model

        # Priority 2: create Gemini model
        try:
            import google.generativeai as genai
        except ImportError:
            raise RuntimeError(
                "No llm_model in Box and google-generativeai not installed. "
                "Set box.llm_model to an OllamaModel or install google-generativeai."
            )
        model_name = (getattr(box, 'llm_model_name', None)
                      or getattr(box, 'gemini_model', 'gemini-2.0-flash-lite'))
        api_key_env_var = getattr(box, 'gemini_api_key_env', 'GOOGLE_API_KEY')
        api_key = os.environ.get(api_key_env_var, '')
        if api_key:
            genai.configure(api_key=api_key)
        return genai.GenerativeModel(model_name)

    # ── Model processing ─────────────────────────────────────────────────

    @staticmethod
    def _process_all_models(
        guided_model_paths: list,
        ufo_ontology_path: str,
        gemini_model_obj,
        output_dir: Path,
    ) -> list:
        """Process all guided models through UFO grounding."""
        from koa_framework.pipelines.ufo_grounding import build_ufo_model_for_contract

        ufo_model_paths = []

        for model_path in guided_model_paths:
            print(f"\n  📄 Processing: {Path(model_path).name}")

            ufo_content = _generate_ufo_model(
                model_path, ufo_ontology_path, gemini_model_obj,
            )
            if not ufo_content:
                continue

            output_path = _save_ufo_model(ufo_content, model_path, output_dir)
            print(f"    ✅ Saved: {output_path.name} ({len(ufo_content):,} chars)")
            ufo_model_paths.append(str(output_path))

            time.sleep(API_RATE_LIMIT_PAUSE_SECONDS)

        return ufo_model_paths


# ── Helpers ──────────────────────────────────────────────────────────────

def _generate_ufo_model(model_path: str, ufo_ontology_path: str, gemini_model_obj) -> str:
    """Generate a UFO-grounded model for a single contract."""
    from koa_framework.pipelines.ufo_grounding import build_ufo_model_for_contract

    try:
        ufo_content = build_ufo_model_for_contract(
            contract_prolog_path=Path(model_path),
            base_ontology_path=Path(ufo_ontology_path),
            gemini_model=gemini_model_obj,
        )
        if not ufo_content or len(ufo_content.strip()) < 100:
            print(f"    ❌ Failed to generate UFO model")
            return ""
        return ufo_content
    except Exception as exc:
        print(f"    ❌ Error processing {Path(model_path).name}: {exc}")
        traceback.print_exc()
        return ""


def _save_ufo_model(ufo_content: str, source_model_path: str, output_dir: Path) -> Path:
    """Save a UFO-grounded model with appropriate naming."""
    contract_id = _derive_contract_id(Path(source_model_path).stem)
    output_filename = f"KOA_UFO_{contract_id}.pl"
    output_path = output_dir / output_filename
    output_path.write_text(ufo_content, encoding='utf-8')
    return output_path


def _derive_contract_id(filename_stem: str) -> str:
    """Derive a clean contract ID from a filename stem.

    Example: 'KOA_Contrato_OCS_076_2023' → 'ocs_076_2023'
    """
    # Try OCS pattern first
    ocs_match = re.search(r'OCS[_\s]*(\d+)[_\s]*(\d{4})', filename_stem, re.I)
    if ocs_match:
        number, year = ocs_match.groups()
        return f"ocs_{number}_{year}"

    # Fallback: normalized filename
    contract_id = filename_stem.lower()
    contract_id = re.sub(r'[^a-z0-9]+', '_', contract_id)
    return contract_id.strip('_')
