import os
from pathlib import Path

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box


class SemanticBridgeJob(Job):
    """
    Stage 6: Semantic Ground Bootstrapping — deterministic lexical bridge

    Based on new_notebooks/6_KOA_Semantic_Ground_Bootstrapping.ipynb

    Reads the semantic requirements Prolog file (output of Stage 5) and
    each UFO contract model (output of Stage 4), then builds a
    deterministic lexical bridge: intent→clause, question→clause,
    concept→clause scoring with Prolog utility rules.

    Generates one KOA_semantic_ground_{contract_id}.pl per contract,
    and a combined KOA_semantic_bridge.ttl (kept for backward compat).

    Expects in Box:
        - artifacts['stage5_prolog']: Path to requirements .pl
        - artifacts['stage4_models']: List of UFO .pl paths
        - output_dir: Directory to save outputs
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        # Need the requirements Prolog from Stage 5
        req_pl = box.artifacts.get("stage5_prolog")
        if not req_pl or not os.path.isfile(req_pl):
            # Fallback: try semantic_requirements_file (YAML) — old compat
            if box.semantic_requirements_file and os.path.isfile(box.semantic_requirements_file):
                return True
            print("⚠️  No semantic requirements Prolog file from Stage 5.")
            return False

        # Need at least one UFO model from Stage 4
        ufo_models = box.artifacts.get("stage4_models", [])
        if not ufo_models:
            print("⚠️  No UFO models from Stage 4. Will try Stage 3 models as fallback.")
            s3 = box.artifacts.get("stage3_models", [])
            if not s3:
                print("⚠️  No Stage 3 models either.")
                return False

        return True

    def execute(self, box: Box) -> Box:
        print("=== Stage 6: Semantic Ground Bootstrapping ===")

        from koa_framework.pipelines.semantic_bridge import run_semantic_ground

        output_dir = box.output_dir
        os.makedirs(output_dir, exist_ok=True)

        req_pl = box.artifacts.get("stage5_prolog")

        # Determine contract models to use (prefer Stage 4, fallback Stage 3)
        contract_models = box.artifacts.get("stage4_models", [])
        if not contract_models:
            contract_models = box.artifacts.get("stage3_models", [])
            print("  ℹ️  Using Stage 3 models (no Stage 4 UFO models).")

        # Filter to only existing files
        contract_models = [p for p in contract_models if os.path.isfile(p)]

        if not req_pl or not os.path.isfile(req_pl):
            # Fallback: old-style YAML-only bridge (for backward compat)
            print("  ℹ️  No requirements .pl — falling back to legacy TTL bridge.")
            bridge_content = self._legacy_ttl_bridge(box)
            out_path = os.path.join(output_dir, "KOA_semantic_bridge.ttl")
            Path(out_path).write_text(bridge_content, encoding="utf-8")
            box.semantic_bridge_file = out_path
            box.artifacts["stage6_completed"] = True
            print(f"  ✅ Legacy bridge: {Path(out_path).name}")
            return box

        print(f"  📖 Requirements: {Path(req_pl).name}")
        print(f"  📖 Contract models: {len(contract_models)}")

        generated = run_semantic_ground(
            requirements_pl_path=req_pl,
            contract_pl_paths=contract_models,
            output_dir=output_dir,
        )

        # Store in box
        box.artifacts["stage6_ground_files"] = generated
        box.artifacts["stage6_completed"] = True

        # Set semantic_bridge_file to first ground file for compat
        if generated:
            box.semantic_bridge_file = generated[0]

        print(f"\n✅ Stage 6 complete: {len(generated)} ground files generated")
        return box

    def _legacy_ttl_bridge(self, box: Box) -> str:
        """Fallback: generate simple TTL bridge from YAML (old behavior)."""
        import yaml

        lines = [
            "@prefix : <http://koa.framework/bridge#> .",
            "@prefix koa: <http://koa.framework/ontology#> .",
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
            "",
            "# Semantic Bridge - Legacy fallback (simple TTL)",
            "",
        ]

        req_file = box.semantic_requirements_file
        if not req_file or not os.path.isfile(req_file):
            return "\n".join(lines)

        with open(req_file, "r", encoding="utf-8") as f:
            requirements = yaml.safe_load(f)

        # Handle both old format (competency_questions) and new format (question_frames)
        questions = requirements.get("competency_questions", [])
        if not questions:
            questions = requirements.get("question_frames", [])

        for i, q in enumerate(questions, 1):
            if isinstance(q, str):
                qid, text = f"q{i}", q
            else:
                qid = q.get("id", f"q{i}")
                text = q.get("question") or q.get("text") or q.get("label") or ""
            if text.strip():
                lines.append(f":{qid} a :CompetencyQuestion ;")
                lines.append(f'    rdfs:label "{text.strip()}" .')
                lines.append("")

        return "\n".join(lines)
