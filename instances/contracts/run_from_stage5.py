"""
Script para executar o pipeline a partir do Stage 5 (Semantic Unpacking).
Usa os artefatos já gerados pelos Stages 1-4 anteriores.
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
from koa_framework.pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob


def main():
    base_dir = Path(__file__).parent.parent.parent
    contracts_dir = base_dir / "data" / "contratos"
    output_dir = base_dir / "data" / "modelos"
    ufo_ontology = output_dir / "UFO_Service_Contract_Ontology_v2.pl"
    questions_file = base_dir / "data" / "KOA_user_information_needs.txt"
    bootstrap_file = output_dir / "KOA_ontology_bootstrap.pl"

    # Find Stage 3 models (KOA_Contrato_*.pl)
    all_koa = sorted(glob.glob(str(output_dir / "KOA_Contrato_*.pl")))
    stage3_models = all_koa

    # Find Stage 4 UFO models
    stage4_models = sorted(glob.glob(str(output_dir / "KOA_UFO_*.pl")))

    print("=" * 60)
    print("KOA Framework - Pipeline a partir do Stage 5")
    print("=" * 60)
    print(f"📂 Output dir: {output_dir}")
    print(f"📋 Questions: {questions_file}")
    print(f"📖 Stage 3 models: {len(stage3_models)}")
    print(f"📖 Stage 4 UFO models: {len(stage4_models)}")
    for m in stage4_models:
        print(f"   - {Path(m).name}")
    print("=" * 60)

    if not questions_file.exists():
        print("❌ Arquivo de perguntas não encontrado!")
        return

    # Build pre-populated Box
    box = Box()
    box.input_dir = str(contracts_dir)
    box.output_dir = str(output_dir)
    box.competency_questions_file = str(questions_file)
    box.domain = "contratos_bndes"
    box.language = "pt"
    box.use_local_llm = False
    box.gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash-lite")
    box.gemini_api_key_env = "GOOGLE_API_KEY"
    box.ufo_ontology_file = str(ufo_ontology) if ufo_ontology.exists() else None
    box.ontology_bootstrap_file = str(bootstrap_file) if bootstrap_file.exists() else None
    box.semantic_requirements_file = None  # Will be set by Stage 5

    # Simulate completed stages 1-4
    box.artifacts['stage1_completed'] = True
    box.artifacts['stage2_completed'] = True
    box.artifacts['stage3_completed'] = True
    box.artifacts['stage3_models'] = stage3_models
    box.artifacts['stage4_completed'] = True
    box.artifacts['stage4_models'] = stage4_models

    # Build pipeline with only stages 5-6
    pipeline = Pipeline(jobs=[
        SemanticUnpackingJob(),  # Stage 5: Gemini-based semantic extraction
        SemanticBridgeJob(),     # Stage 6: Deterministic lexical bridge
    ])

    print("\n🚀 Executando Stages 5-6 (novos)...\n")

    try:
        result = pipeline.run(box)

        print("\n" + "=" * 60)
        print("✅ Pipeline (Stages 5-6) executada com sucesso!")
        print("=" * 60)

        print(f"  semantic_requirements: {result.semantic_requirements_file or 'N/A'}")
        print(f"  semantic_bridge: {result.semantic_bridge_file or 'N/A'}")

        print("\n📁 Artefatos:")
        for key, value in result.artifacts.items():
            if isinstance(value, list):
                print(f"  {key}: {len(value)} items")
                for item in value:
                    print(f"    - {Path(item).name if isinstance(item, str) else item}")
            elif isinstance(value, bool):
                print(f"  {key}: {'✅' if value else '❌'}")
            else:
                v_str = str(value)
                if len(v_str) > 100:
                    v_str = v_str[:100] + "..."
                print(f"  {key}: {v_str}")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Erro: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
