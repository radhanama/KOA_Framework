import os
from pathlib import Path

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.job import Job


class SemanticUnpackingJob(Job):
    """
    Stage 5: Semantic Unpacking — Gemini-based semantic extraction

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
        input_file = getattr(box, "competency_questions_file", None)
        if not input_file or not os.path.isfile(input_file):
            print("⚠️  No competency questions file found.")
            return False
        return True

    def execute(self, box: Box) -> Box:
        print("=== Stage 5: Semantic Unpacking (Gemini) ===")

        from koa_framework.pipelines.semantic_extraction import run_semantic_unpacking
        import google.generativeai as genai

        # Configure Gemini
        model_name = getattr(box, "gemini_model", "gemini-2.0-flash-lite")
        api_key_env = getattr(box, "gemini_api_key_env", "GOOGLE_API_KEY")
        api_key = os.environ.get(api_key_env, "")
        if api_key:
            genai.configure(api_key=api_key)

        output_dir = box.output_dir
        language = getattr(box, "language", "pt")
        domain = getattr(box, "domain", "contracts")

        result = run_semantic_unpacking(
            input_text_path=box.competency_questions_file,
            output_dir=output_dir,
            model_name=model_name,
            language=language,
            domain=domain,
        )

        # Store paths in box
        box.semantic_requirements_file = result["yaml"]
        box.artifacts["stage5_json"] = result["json"]
        box.artifacts["stage5_yaml"] = result["yaml"]
        box.artifacts["stage5_prolog"] = result["prolog"]
        box.artifacts["stage5_completed"] = True

        print(f"\n✅ Stage 5 complete:")
        print(f"    JSON:   {Path(result['json']).name}")
        print(f"    YAML:   {Path(result['yaml']).name}")
        print(f"    Prolog: {Path(result['prolog']).name}")
        return box
