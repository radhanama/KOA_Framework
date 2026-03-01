"""Initial Onboarding — documents → Prolog base models via LLM.

Domain-agnostic: processes text files from ``input_dir`` and converts
each to a Prolog model using ``OntologyGenerationAgent``.

The domain-specific behaviour is controlled by two optional Box
attributes:

* ``prompt_template`` — injected into the agent (see
  ``OntologyGenerationAgent`` for placeholder details).
* ``file_extensions`` — list of glob patterns to match input files
  (default ``["*.txt"]``).
"""

import os
import logging
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)


class OnboardingJob(Job):
    """
    Initial Onboarding — generate Prolog base models from document files.

    Based on new_notebooks/1_KOA_Onboarding.ipynb.
    Uses the OntologyGenerationAgent with multi-part generation support.

    Expects in Box:
        - input_dir: Directory with document files
        - output_dir: Directory to save generated .pl files
        - llm_model_name or gemini_model: Model name (default: gemini-2.0-flash-lite)
        - max_output_tokens: Token limit (default: 8192)
        - temperature: Generation temperature (default: 0.2)
        - max_continuation_calls: Max continuation attempts (default: 6)
        - prompt_template (optional): Domain-specific prompt for the agent
        - file_extensions (optional): List of glob patterns (default: ["*.txt"])
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that input directory exists and contains matching files."""
        input_dir = getattr(box, 'input_dir', None)
        if not input_dir or not os.path.isdir(input_dir):
            return False
        extensions = getattr(box, 'file_extensions', None) or ["*.txt"]
        input_path = Path(input_dir)
        for ext in extensions:
            if list(input_path.glob(ext)):
                return True
        return False

    def execute(self, box: Box) -> Box:
        """Generate Prolog models from document files."""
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
        prompt_template = getattr(box, 'prompt_template', None)
        llm_model = getattr(box, 'llm_model', None)
        extensions = getattr(box, 'file_extensions', None) or ["*.txt"]
        generated_model_paths = self._process_all_documents(
            input_dir, output_dir, agent_config, llm_model,
            prompt_template=prompt_template, file_extensions=extensions,
        )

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

    # ── Document processing ──────────────────────────────────────────────

    @staticmethod
    def _process_all_documents(
        input_dir: Path,
        output_dir: Path,
        agent_config: dict,
        llm_model=None,
        *,
        prompt_template: str | None = None,
        file_extensions: list[str] | None = None,
    ) -> list:
        """Process all matching document files and return paths of generated models."""
        from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent

        extensions = file_extensions or ["*.txt"]
        generated_model_paths = []

        # Collect files from all extensions
        doc_files: list[Path] = []
        for ext in extensions:
            doc_files.extend(input_dir.glob(ext))
        doc_files = sorted(set(doc_files))

        for doc_file in doc_files:
            print(f"\n📄 Processing: {doc_file.name}")

            prolog_model = _generate_prolog_for_document(
                doc_file, agent_config, llm_model, prompt_template=prompt_template,
            )
            if not prolog_model:
                print(f"  ❌ Failed to generate model for {doc_file.name}")
                continue

            output_path = _save_prolog_model(prolog_model, doc_file, output_dir)
            print(f"  ✅ Saved: {output_path.name}")
            generated_model_paths.append(str(output_path))

        return generated_model_paths


# ── Helpers ──────────────────────────────────────────────────────────────

def _generate_prolog_for_document(
    doc_file: Path,
    agent_config: dict,
    llm_model=None,
    *,
    prompt_template: str | None = None,
) -> str:
    """Generate Prolog ontology from a single document file using LLM."""
    from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent

    agent = OntologyGenerationAgent(
        file_path=str(doc_file),
        model_name=agent_config["model_name"],
        max_output_tokens=agent_config["max_output_tokens"],
        temperature=agent_config["temperature"],
        max_continuation_calls=agent_config["max_continuation_calls"],
        llm_model=llm_model,
        prompt_template=prompt_template,
    )
    return agent.generate_prolog_ontology()


def _save_prolog_model(prolog_content: str, source_file: Path, output_dir: Path) -> Path:
    """Save generated Prolog model to .pl file alongside the source."""
    output_filename = source_file.stem + ".pl"
    output_path = output_dir / output_filename
    output_path.write_text(prolog_content, encoding='utf-8')
    return output_path
