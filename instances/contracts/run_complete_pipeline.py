"""
Script para executar o KOA Framework completo com os novos notebooks.

Baseado em new_notebooks/ (1-6):
1. Onboarding inicial — Gemini gera Prolog a partir dos TXT
2. Bootstrap de ontologia — puro Python, extrai TBox do modelo gold
3. Onboarding guiado — Gemini re-gera com bootstrap + example
4. UFO Onboarding — grounding ontológico com UFO (futuro)
5. Unpacking semântico — competency questions → YAML
6. Ponte semântica — semantic bridge TTL

Usa CompleteOnboardingPipeline com todos os Jobs atualizados.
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

def main():
    # Diretórios
    base_dir = Path(__file__).parent.parent.parent
    contracts_dir = base_dir / "data" / "contratos"
    output_dir = base_dir / "data" / "modelos"
    ufo_ontology = base_dir / "data" / "modelos" / "UFO_Service_Contract_Ontology_v2.pl"
    
    # Arquivo de perguntas de competência (se existir)
    questions_file = base_dir / "data" / "KOA_user_information_needs.txt"
    
    # Validar que existe pelo menos um contrato
    if not contracts_dir.exists() or not list(contracts_dir.glob("*.txt")):
        print(f"❌ Nenhum contrato .txt encontrado em {contracts_dir}")
        return
    
    print("=" * 60)
    print("KOA Framework - Pipeline Completa")
    print("=" * 60)
    print(f"📂 Contratos: {contracts_dir}")
    print(f"📂 Saída: {output_dir}")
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
        use_local_llm=False,  # Usa Gemini API
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-2.0-flash-lite"),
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
        print(f"  ontology_bootstrap: {result.ontology_bootstrap_file or 'N/A'}")
        print(f"  semantic_requirements: {result.semantic_requirements_file or 'N/A'}")
        print(f"  semantic_bridge: {result.semantic_bridge_file or 'N/A'}")
        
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
    # Verificar API key
    if not os.environ.get("GOOGLE_API_KEY"):
        print("⚠️  GOOGLE_API_KEY não configurada!")
        print("   Execute: export GOOGLE_API_KEY='sua-chave'")
        exit(1)
    
    main()
