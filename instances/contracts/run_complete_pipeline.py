"""
Script para executar o KOA Framework completo com os novos notebooks.

Baseado em new_notebooks/ (1-6):
1. Onboarding inicial — LLM gera Prolog a partir dos TXT
2. Bootstrap de ontologia — puro Python, extrai TBox do modelo gold
3. Onboarding guiado — LLM re-gera com bootstrap + example
4. UFO Onboarding — grounding ontológico com UFO (se ontologia disponível)
5. Unpacking semântico — competency questions → YAML
6. Ponte semântica — semantic bridge TTL

Usa CompleteOnboardingPipeline com todos os Jobs atualizados.

Suporta Ollama (local GPU) e Gemini (cloud API).
"""

import os
import sys
from pathlib import Path

# Load .env if exists
env_file = Path(__file__).parent.parent.parent / ".env"
if env_file.exists():
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

from koa_framework.pipelines.complete_onboarding_pipeline import CompleteOnboardingPipeline


def create_llm_model(use_local: bool, ollama_model: str, gemini_model: str):
    """Create an LLM model object based on configuration."""
    if use_local:
        from koa_framework.llm.ollama_model import OllamaModel
        print(f"🤖 Using local Ollama: {ollama_model}")
        return OllamaModel(model_name=ollama_model)
    else:
        import google.generativeai as genai
        api_key = os.environ.get("GOOGLE_API_KEY", "")
        if not api_key:
            print("⚠️  GOOGLE_API_KEY não configurada!")
            print("   Execute: export GOOGLE_API_KEY='sua-chave'")
            sys.exit(1)
        genai.configure(api_key=api_key)
        print(f"🤖 Using Gemini Cloud: {gemini_model}")
        return genai.GenerativeModel(gemini_model)


def main():
    # Configuração via variáveis de ambiente
    use_local_llm = os.environ.get("LLM_PROVIDER", "ollama").lower() == "ollama"
    ollama_model_name = os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
    gemini_model_name = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash-lite")

    # Diretórios
    base_dir = Path(__file__).parent.parent.parent
    contracts_dir = base_dir / "data" / "contratos"
    output_dir = base_dir / "data" / "modelos"
    ufo_ontology = output_dir / "UFO_Service_Contract_Ontology_v2.pl"

    # Arquivo de perguntas de competência (se existir)
    questions_file = base_dir / "data" / "KOA_user_information_needs.txt"

    # Validar que existe pelo menos um contrato
    if not contracts_dir.exists() or not list(contracts_dir.glob("*.txt")):
        print(f"❌ Nenhum contrato .txt encontrado em {contracts_dir}")
        return

    # Criar modelo LLM
    llm_model = create_llm_model(use_local_llm, ollama_model_name, gemini_model_name)

    print("=" * 60)
    print("KOA Framework - Pipeline Completa")
    print("=" * 60)
    print(f"📂 Contratos: {contracts_dir}")
    print(f"📂 Saída: {output_dir}")
    print(f"🤖 LLM: {type(llm_model).__name__} ({ollama_model_name if use_local_llm else gemini_model_name})")
    print(f"📖 UFO Ontology: {ufo_ontology if ufo_ontology.exists() else 'N/A (UFO onboarding será pulado)'}")
    print(f"📋 Perguntas: {questions_file if questions_file.exists() else 'N/A (Semantic steps serão pulados)'}")
    print("=" * 60)

    # Criar pipeline
    pipeline = CompleteOnboardingPipeline(
        input_dir=str(contracts_dir),
        output_dir=str(output_dir),
        competency_questions_file=str(questions_file) if questions_file.exists() else "",
        domain="contratos_bndes",
        language="pt",
        use_local_llm=use_local_llm,
        llm_model=llm_model,
        llm_model_name=ollama_model_name if use_local_llm else gemini_model_name,
        ollama_model=ollama_model_name,
        gemini_model=gemini_model_name,
        gemini_api_key_env="GOOGLE_API_KEY",
        ufo_ontology_file=str(ufo_ontology) if ufo_ontology.exists() else None,
    )

    # Executar pipeline completa
    print("\n🚀 Executando pipeline completa...\n")

    try:
        result = pipeline.run()

        print("\n" + "=" * 60)
        print("✅ Pipeline executada com sucesso!")
        print("=" * 60)

        # Print results summary
        print(f"  ontology_bootstrap: {getattr(result, 'ontology_bootstrap_file', 'N/A')}")
        print(f"  semantic_requirements: {getattr(result, 'semantic_requirements_file', 'N/A')}")
        print(f"  semantic_bridge: {getattr(result, 'semantic_bridge_file', 'N/A')}")

        print("\n📁 Artefatos gerados:")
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
        print(f"\n❌ Erro durante execução: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
