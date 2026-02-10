"""
Script para executar o pipeline a partir do Stage 4 (UFO Onboarding).
Usa os artefatos já gerados pelos Stages 1-3 anteriores.
"""

import os
import sys
from pathlib import Path
import glob

# Load .env
env_file = Path(__file__).parent.parent.parent / ".env"
if env_file.exists():
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.pipeline import Pipeline
from koa_framework.pipeline.jobs.ufo_onboarding_job import UFOOnboardingJob
from koa_framework.pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob


def main():
    base_dir = Path(__file__).parent.parent.parent
    contracts_dir = base_dir / "data" / "contratos"
    output_dir = base_dir / "data" / "modelos"
    ufo_ontology = output_dir / "UFO_Service_Contract_Ontology_v2.pl"
    questions_file = base_dir / "data" / "KOA_user_information_needs.txt"
    bootstrap_file = output_dir / "KOA_ontology_bootstrap.pl"

    # Find existing Stage 3 models (KOA_*.pl but NOT KOA_ontology_bootstrap, KOA_UFO_*, KOA_semantic_*)
    all_koa = sorted(glob.glob(str(output_dir / "KOA_*.pl")))
    stage3_models = [
        p for p in all_koa
        if not Path(p).name.startswith("KOA_ontology_bootstrap")
        and not Path(p).name.startswith("KOA_UFO_")
        and not Path(p).name.startswith("KOA_semantic_")
    ]

    print("=" * 60)
    print("KOA Framework - Pipeline a partir do Stage 4")
    print("=" * 60)
    print(f"📂 Output dir: {output_dir}")
    print(f"📖 UFO Ontology: {ufo_ontology}")
    print(f"📖 Bootstrap: {bootstrap_file}")
    print(f"📋 Stage 3 models ({len(stage3_models)}):")
    for m in stage3_models:
        print(f"   - {Path(m).name}")
    print(f"📋 Questions: {questions_file}")
    print("=" * 60)

    if not stage3_models:
        print("❌ Nenhum modelo Stage 3 (KOA_*.pl) encontrado!")
        return

    if not ufo_ontology.exists():
        print("❌ UFO ontology file não encontrado!")
        return

    # Build pre-populated Box
    box = Box()
    box.input_dir = str(contracts_dir)
    box.output_dir = str(output_dir)
    box.competency_questions_file = str(questions_file) if questions_file.exists() else None
    box.domain = "contratos_bndes"
    box.language = "pt"
    box.use_local_llm = False
    box.gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash-lite")
    box.gemini_api_key_env = "GOOGLE_API_KEY"
    box.ufo_ontology_file = str(ufo_ontology)
    box.ontology_bootstrap_file = str(bootstrap_file)

    # Simulate completed stages 1-3
    box.artifacts['stage1_completed'] = True
    box.artifacts['stage1_models'] = stage3_models  # not needed but for completeness
    box.artifacts['stage2_completed'] = True
    box.artifacts['gold_model'] = stage3_models[0] if stage3_models else None
    box.artifacts['stage3_completed'] = True
    box.artifacts['stage3_models'] = stage3_models

    # Build pipeline with only stages 4-6
    pipeline = Pipeline(jobs=[
        UFOOnboardingJob(),      # Stage 4
        SemanticUnpackingJob(),  # Stage 5
        SemanticBridgeJob(),     # Stage 6
    ])

    print("\n🚀 Executando Stages 4-6...\n")

    try:
        result = pipeline.run(box)

        print("\n" + "=" * 60)
        print("✅ Pipeline (Stages 4-6) executada com sucesso!")
        print("=" * 60)

        print(f"  semantic_requirements: {result.semantic_requirements_file or 'N/A'}")
        print(f"  semantic_bridge: {result.semantic_bridge_file or 'N/A'}")

        print("\n📁 Artefatos:")
        for key, value in result.artifacts.items():
            if isinstance(value, list):
                print(f"  {key}: {len(value)} items")
                for item in value:
                    print(f"    - {item}")
            elif isinstance(value, bool):
                print(f"  {key}: {'✅' if value else '❌'}")
            else:
                print(f"  {key}: {value}")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Erro: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
