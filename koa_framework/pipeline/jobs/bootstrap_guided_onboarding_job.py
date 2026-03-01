"""Bootstrap-Guided Onboarding — re-onboarding with frozen TBox schema guidance.

Domain-agnostic: processes document files from ``input_dir`` with a TBox
bootstrap and gold example.  The ``file_extensions`` Box attribute
controls which files to match (default ``["*.txt"]``).
"""

import os
import time
import logging
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box

logger = logging.getLogger(__name__)

API_RATE_LIMIT_PAUSE_SECONDS = 2


class BootstrapGuidedOnboardingJob(Job):
    """
    Bootstrap-Guided Onboarding — re-onboarding with schema guidance

    Based on new_notebooks/3_KOA_Onboarding_from_Bootstrap.ipynb

    Uses:
    - The frozen TBox bootstrap from ontology bootstrapping as schema guidance
    - A "gold" .pl model from onboarding as few-shot example
    - Raw document files as input

    Produces new, better-structured .pl models that conform to the TBox vocabulary.

    Expects in Box:
        - input_dir: Directory with document files
        - output_dir: Directory to save .pl files
        - ontology_bootstrap_file: Path to bootstrap .pl
        - artifacts['gold_model']: Path to example .pl from onboarding
        - artifacts['bootstrap_completed']: Must be True
        - file_extensions (optional): List of glob patterns (default: ["*.txt"])
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validate that bootstrap completed and bootstrap + gold example exist."""
        if not box.artifacts.get('bootstrap_completed'):
            print("⚠️  Bootstrap not completed. Guided onboarding needs the TBox.")
            return False

        bootstrap_path = getattr(box, 'ontology_bootstrap_file', None)
        if not bootstrap_path or not os.path.isfile(bootstrap_path):
            print("⚠️  Bootstrap file not found.")
            return False

        gold_model_path = box.artifacts.get('gold_model')
        if not gold_model_path or not os.path.isfile(gold_model_path):
            print("⚠️  Gold model (example) not found.")
            return False

        input_dir = getattr(box, 'input_dir', None)
        if not input_dir or not os.path.isdir(input_dir):
            return False

        return True

    def execute(self, box: Box) -> Box:
        """Re-onboard documents with TBox schema guidance."""
        print("=== Bootstrap-Guided Onboarding ===")

        from koa_framework.pipelines.guided_onboarding import ModelGenerationAgent

        input_dir = Path(box.input_dir)
        output_dir = Path(box.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        bootstrap_content = _read_text_file(box.ontology_bootstrap_file)
        gold_example_content = _read_text_file(box.artifacts['gold_model'])
        model_name = (getattr(box, 'llm_model_name', None)
                      or getattr(box, 'gemini_model', 'gemini-2.0-flash-lite'))
        llm_model = getattr(box, 'llm_model', None)
        extensions = getattr(box, 'file_extensions', None) or ["*.txt"]

        print(f"  📖 Bootstrap: {Path(box.ontology_bootstrap_file).name}")
        print(f"  📖 Example: {Path(box.artifacts['gold_model']).name}")
        print(f"  🤖 Model: {type(llm_model).__name__ if llm_model else model_name}")

        generated_model_paths = self._process_all_documents(
            input_dir, output_dir,
            bootstrap_content, gold_example_content,
            model_name, llm_model,
            file_extensions=extensions,
        )

        box.artifacts['guided_models'] = generated_model_paths
        box.artifacts['guided_completed'] = True

        print(f"\n✅ Guided onboarding complete: {len(generated_model_paths)} bootstrap-guided models generated")
        return box

    # ── Document processing ──────────────────────────────────────────────

    @staticmethod
    def _process_all_documents(
        input_dir: Path,
        output_dir: Path,
        bootstrap_content: str,
        gold_example_content: str,
        model_name: str,
        llm_model=None,
        *,
        file_extensions: list[str] | None = None,
    ) -> list:
        """Process all matching document files with schema guidance and return generated paths."""
        from koa_framework.pipelines.guided_onboarding import ModelGenerationAgent

        extensions = file_extensions or ["*.txt"]
        generated_model_paths = []

        # Collect files from all extensions
        doc_files: list[Path] = []
        for ext in extensions:
            doc_files.extend(input_dir.glob(ext))
        doc_files = sorted(set(doc_files))

        for doc_file in doc_files:
            print(f"\n  📄 Processing: {doc_file.name}")

            prolog_model = _generate_guided_model(
                doc_file, bootstrap_content, gold_example_content, model_name, llm_model,
            )

            if not prolog_model or len(prolog_model.strip()) < 50:
                print(f"    ❌ Failed to generate model")
                continue

            output_path = _save_guided_model(prolog_model, doc_file, output_dir)
            print(f"    ✅ Saved: {output_path.name}")
            generated_model_paths.append(str(output_path))

            time.sleep(API_RATE_LIMIT_PAUSE_SECONDS)

        return generated_model_paths


# ── Helpers ──────────────────────────────────────────────────────────────

def _read_text_file(file_path: str) -> str:
    """Read a text file and return its content."""
    with open(file_path, 'r', encoding='utf-8') as text_file:
        return text_file.read()


def _generate_guided_model(
    doc_file: Path,
    bootstrap_content: str,
    gold_example_content: str,
    model_name: str,
    llm_model=None,
) -> str:
    """Generate a TBox-guided Prolog model for a single document."""
    from koa_framework.pipelines.guided_onboarding import ModelGenerationAgent

    agent = ModelGenerationAgent(
        file_path=str(doc_file),
        bootstrap=bootstrap_content,
        example=gold_example_content,
        model_name=model_name,
        llm_model=llm_model,
    )
    return agent.generate_prolog_model()


def _save_guided_model(prolog_content: str, source_file: Path, output_dir: Path) -> Path:
    """Save a guided Prolog model with KOA_ prefix."""
    sanitized_stem = source_file.stem.replace(" ", "_")
    output_filename = f"KOA_{sanitized_stem}.pl"
    output_path = output_dir / output_filename
    output_path.write_text(prolog_content, encoding='utf-8')
    return output_path
