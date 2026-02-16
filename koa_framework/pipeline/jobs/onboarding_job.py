"""Initial Onboarding — TXT contracts → Prolog base models via LLM."""

import os
import logging
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)


class OnboardingJob(Job):
    """
    Initial Onboarding — generate Prolog base models from TXT contract files.

    Based on new_notebooks/1_KOA_Onboarding.ipynb.
    Uses the OntologyGenerationAgent with multi-part generation support.

    Expects in Box:
        - input_dir: Directory with .txt contracts
        - output_dir: Directory to save generated .pl files
        - llm_model_name or gemini_model: Model name (default: gemini-2.0-flash-lite)
        - max_output_tokens: Token limit (default: 8192)
        - temperature: Generation temperature (default: 0.2)
        - max_continuation_calls: Max continuation attempts (default: 6)
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that input directory exists and contains .txt files."""
        input_dir = getattr(box, 'input_dir', None)
        if not input_dir or not os.path.isdir(input_dir):
            return False
        contract_files = list(Path(input_dir).glob("*.txt"))
        return len(contract_files) > 0

    def execute(self, box: Box) -> Box:
        """Generate Prolog models from contract .txt files."""
        print("=== Onboarding ===")

        try:
            from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent
        except ImportError:
            print("⚠️  gemini_onboarding module not found. Skipping onboarding.")
            return box

        input_dir = Path(box.input_dir)
        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        agent_config = self._read_agent_config(box)
        # Pass pre-configured LLM model if available
        llm_model = getattr(box, 'llm_model', None)
        generated_model_paths = self._process_all_contracts(input_dir, output_dir, agent_config, llm_model)

        box.artifacts['onboarding_models'] = generated_model_paths
        box.artifacts['onboarding_completed'] = True

        print(f"\n✅ Onboarding complete: {len(generated_model_paths)} models generated")
        return box

    # ── Configuration ────────────────────────────────────────────────────

    @staticmethod
    def _read_agent_config(box: Box) -> dict:
        """Read generation agent configuration from the Box."""
        return {
            "model_name": getattr(box, 'llm_model_name', None)
                          or getattr(box, 'gemini_model', 'gemini-2.0-flash-lite'),
            "max_output_tokens": getattr(box, 'max_output_tokens', 8192),
            "temperature": getattr(box, 'temperature', 0.2),
            "max_continuation_calls": getattr(box, 'max_continuation_calls', 6),
        }

    # ── Contract processing ──────────────────────────────────────────────

    @staticmethod
    def _process_all_contracts(
        input_dir: Path,
        output_dir: Path,
        agent_config: dict,
        llm_model=None,
    ) -> list:
        """Process all .txt contract files and return paths of generated models."""
        from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent

        generated_model_paths = []

        for contract_file in input_dir.glob("*.txt"):
            print(f"\n📄 Processing: {contract_file.name}")

            prolog_model = _generate_prolog_for_contract(contract_file, agent_config, llm_model)
            if not prolog_model:
                print(f"  ❌ Failed to generate model for {contract_file.name}")
                continue

            output_path = _save_prolog_model(prolog_model, contract_file, output_dir)
            print(f"  ✅ Saved: {output_path.name}")
            generated_model_paths.append(str(output_path))

        return generated_model_paths


# ── Helpers ──────────────────────────────────────────────────────────────

def _generate_prolog_for_contract(contract_file: Path, agent_config: dict, llm_model=None) -> str:
    """Generate Prolog ontology from a single contract file using LLM."""
    from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent

    agent = OntologyGenerationAgent(
        file_path=str(contract_file),
        model_name=agent_config["model_name"],
        max_output_tokens=agent_config["max_output_tokens"],
        temperature=agent_config["temperature"],
        max_continuation_calls=agent_config["max_continuation_calls"],
        llm_model=llm_model,
    )
    return agent.generate_prolog_ontology()


def _save_prolog_model(prolog_content: str, source_file: Path, output_dir: Path) -> Path:
    """Save generated Prolog model to .pl file alongside the source."""
    output_filename = source_file.stem + ".pl"
    output_path = output_dir / output_filename
    output_path.write_text(prolog_content, encoding='utf-8')
    return output_path
