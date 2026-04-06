"""
Instância do KOA Framework para Contratos

Este script configura e executa o pipeline completo do KOA Framework
especificamente para análise de contratos, seguindo o fluxo dos notebooks.

Usa prompts customizados do módulo prompts.py para melhor
extração de informações de contratos brasileiros.

Suporta Ollama (local GPU) e Gemini (cloud API).
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from koa_framework.pipelines import create_pipeline
from instances.contracts.prompts import (
    CONTRACTS_COMPETENCY_QUESTIONS,
    CONTRACTS_ONBOARDING_GENERATE,
    CONTRACTS_BOOTSTRAP_GUIDED,
)
from instances.contracts.config import (
    CONTRACTS_DIR,
    OUTPUT_DIR,
    COMPETENCY_QUESTIONS_FILE,
    USE_LOCAL_LLM,
    OLLAMA_MODEL,
    GEMINI_MODEL,
    DOMAIN,
    LANGUAGE,
    ensure_directories,
    get_config_summary,
)

# ==============================================================================
# CONFIGURAÇÃO - Importada do config.py
# ==============================================================================

# Configuração agora vem do módulo config
# Você pode sobrescrever aqui se necessário, mas prefira editar config.py

# ==============================================================================
# SETUP
# ==============================================================================

def setup_directories():
    """Cria os diretórios necessários se não existirem"""
    ensure_directories()
    print(f"✅ Diretórios criados:")
    print(f"   - Contratos: {CONTRACTS_DIR}")
    print(f"   - Modelos: {OUTPUT_DIR}")


def create_sample_data():
    """Cria dados de exemplo para demonstração carregando contratos dos arquivos TXT"""
    
    # Diretório com os dados de exemplo
    sample_data_dir = Path(__file__).parent / "sample_data"
    
    # Arquivos de contrato (mantém o nome original sem prefixo)
    contract_files = [
        "048_2022_ETL.txt",
        "195_2022_SQL_SERVER.txt",
        "225_2024_AWS.txt",
        "278_2023_ORACLE.txt",
    ]
    
    # Garantir que o diretório de contratos existe
    Path(CONTRACTS_DIR).mkdir(parents=True, exist_ok=True)
    
    # Carregar e salvar cada contrato
    for filename in contract_files:
        source_path = sample_data_dir / filename
        target_path = Path(CONTRACTS_DIR) / filename
        
        # Ler conteúdo do arquivo de exemplo
        with open(source_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Salvar no diretório de contratos
        with open(target_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    # Copiar arquivo de perguntas de competência do sample_data
    source_questions = sample_data_dir / "KOA_user_information_needs.txt"
    
    with open(source_questions, 'r', encoding='utf-8') as f:
        questions_content = f.read()
    
    with open(COMPETENCY_QUESTIONS_FILE, 'w', encoding='utf-8') as f:
        f.write(questions_content)
    
    print(f"\n✅ Dados de exemplo criados:")
    for filename in contract_files:
        print(f"   - {filename}")
    print(f"   - {Path(COMPETENCY_QUESTIONS_FILE).name}")


# ==============================================================================
# PIPELINE EXECUTION
# ==============================================================================

def run_contracts_pipeline():
    """
    Executa o pipeline completo do KOA Framework para contratos.
    
    Etapas executadas:
    1. Onboarding - Extração de conhecimento dos contratos
    2. Bootstrap - Criação da ontologia TBox (schema OWL)
    3. Onboarding Guiado - Re-processamento com estrutura consistente
    4. Unpacking Semântico - Estruturação das perguntas de competência
    5. Ponte Semântica - Mapeamento perguntas → ontologia
    6. Query Engine - Sistema de perguntas e respostas
    """
    
    print("\n" + "="*70)
    print("KOA FRAMEWORK - PIPELINE DE CONTRATOS")
    print("="*70)
    
    # Criar modelo LLM
    llm_model = None
    if USE_LOCAL_LLM:
        from koa_framework.llm.ollama_model import OllamaModel
        ollama_model_name = os.environ.get("OLLAMA_MODEL", OLLAMA_MODEL)
        llm_model = OllamaModel(model_name=ollama_model_name)
        print(f"\n🤖 Modo: LLM Local (Ollama: {ollama_model_name})")
    else:
        api_key = os.environ.get("GOOGLE_API_KEY", "")
        if api_key:
            os.environ["GOOGLE_API_KEY"] = api_key
            print(f"\n🔑 API Key configurada")
        print(f"\n🤖 Modo: Gemini API ({GEMINI_MODEL})")
    
    # Criar pipeline
    print("\n📋 Configurando pipeline...")
    
    pipeline = create_pipeline(
        input_dir=CONTRACTS_DIR,
        output_dir=OUTPUT_DIR,
        competency_questions_file=COMPETENCY_QUESTIONS_FILE,
        domain=DOMAIN,
        language=LANGUAGE,
        use_local_llm=USE_LOCAL_LLM,
        llm_model=llm_model,
        llm_model_name=OLLAMA_MODEL if USE_LOCAL_LLM else GEMINI_MODEL,
        ollama_model=os.environ.get("OLLAMA_MODEL", OLLAMA_MODEL),
        gemini_model=os.environ.get("GEMINI_MODEL", GEMINI_MODEL),
        gemini_api_key_env="GOOGLE_API_KEY",
    )
    
    print(f"✅ Pipeline criado com {len(pipeline.pipeline.jobs)} etapas:")
    for i, job in enumerate(pipeline.pipeline.jobs, 1):
        print(f"   {i}. {job.__class__.__name__}")
    
    # Executar pipeline
    print("\n🚀 Executando pipeline completo...")
    print("   (Isso pode levar alguns minutos dependendo do volume de dados)")
    
    try:
        result = pipeline.run()
        
        print("\n" + "="*70)
        print("✅ PIPELINE EXECUTADO COM SUCESSO!")
        print("="*70)
        
        # Mostrar resultados
        print("\n📊 Estatísticas:")
        print(f"   - Documentos processados: {result.documents_processed}")
        print(f"   - Perguntas de competência: {result.competency_questions_count}")
        
        print("\n📁 Arquivos gerados:")
        print(f"   - Ontologia Bootstrap: {result.ontology_bootstrap_file}")
        print(f"   - Requisitos Semânticos: {result.semantic_requirements_file}")
        print(f"   - Ponte Semântica: {result.semantic_bridge_file}")
        
        if result.prolog_models:
            print(f"\n📄 Modelos Prolog gerados ({len(result.prolog_models)}):")
            for model in result.prolog_models:
                print(f"   - {Path(model).name}")
        
        # Demonstrar query engine
        if result.query_engine:
            print("\n" + "="*70)
            print("🔍 TESTANDO QUERY ENGINE")
            print("="*70)
            
            test_queries = [
                "Qual o valor do contrato 048/2022?",
                "Quem é o contratante do contrato de AWS?",
                "Qual o prazo de vigência do contrato Oracle?"
            ]
            
            for query in test_queries:
                print(f"\n❓ Pergunta: {query}")
                try:
                    response = result.query_engine.query(query)
                    print(f"💬 Resposta: {response}")
                except Exception as e:
                    print(f"⚠️  Erro ao processar query: {e}")
        
        print("\n" + "="*70)
        print("🎉 PROCESSAMENTO COMPLETO!")
        print("="*70)
        
        return result
        
    except Exception as e:
        print(f"\n❌ Erro durante execução do pipeline:")
        print(f"   {e}")
        import traceback
        traceback.print_exc()
        return None


def run_partial_pipeline(until_step: int):
    """
    Executa o pipeline parcialmente até determinada etapa.
    
    Args:
        until_step: Número da etapa (1-6)
            1: Onboarding inicial
            2: Bootstrap ontologia
            3: Onboarding guiado
            4: Unpacking semântico
            5: Ponte semântica
            6: Query engine
    """
    print(f"\n🔧 Executando pipeline até etapa {until_step}...")
    
    # Criar modelo LLM
    llm_model = None
    if USE_LOCAL_LLM:
        from koa_framework.llm.ollama_model import OllamaModel
        llm_model = OllamaModel(model_name=OLLAMA_MODEL)
    
    pipeline = create_pipeline(
        input_dir=CONTRACTS_DIR,
        output_dir=OUTPUT_DIR,
        competency_questions_file=COMPETENCY_QUESTIONS_FILE,
        domain=DOMAIN,
        language=LANGUAGE,
        use_local_llm=USE_LOCAL_LLM,
        llm_model=llm_model,
        llm_model_name=OLLAMA_MODEL if USE_LOCAL_LLM else GEMINI_MODEL,
        ollama_model=OLLAMA_MODEL,
        gemini_model=GEMINI_MODEL,
    )
    
    result = pipeline.run_partial(until_step=until_step)
    
    print(f"✅ Pipeline executado até etapa {until_step}")
    return result


# ==============================================================================
# MAIN
# ==============================================================================

def main():
    """Função principal"""
    
    print("="*70)
    print("KOA FRAMEWORK - INSTÂNCIA PARA CONTRATOS")
    print("="*70)
    
    # Setup
    print("\n1️⃣  Preparando ambiente...")
    setup_directories()
    
    print("\n2️⃣  Criando dados de exemplo...")
    print("   Criando contratos de exemplo:")
    create_sample_data()
    
    # Perguntar ao usuário o que fazer
    print("\n3️⃣  Escolha uma opção:")
    print("   1. Executar pipeline completo (6 etapas)")
    print("   2. Executar pipeline parcial")
    print("   3. Apenas criar dados de exemplo (já feito)")
    
    choice = input("\nOpção [1-3]: ").strip()
    
    if choice == "1":
        result = run_contracts_pipeline()
        
    elif choice == "2":
        step = input("Até qual etapa executar? [1-6]: ").strip()
        try:
            step = int(step)
            if 1 <= step <= 6:
                result = run_partial_pipeline(until_step=step)
            else:
                print("❌ Etapa inválida! Escolha entre 1 e 6.")
        except ValueError:
            print("❌ Valor inválido!")
            
    else:
        print("\n✅ Dados de exemplo criados com sucesso!")
        print(f"\nPara executar o pipeline manualmente:")
        print(f"```python")
        print(f"from koa_framework.pipelines import create_pipeline")
        print(f"")
        print(f"pipeline = create_pipeline(")
        print(f"    input_dir='{CONTRACTS_DIR}',")
        print(f"    output_dir='{OUTPUT_DIR}',")
        print(f"    competency_questions_file='{COMPETENCY_QUESTIONS_FILE}'")
        print(f")")
        print(f"")
        print(f"result = pipeline.run()")
        print(f"```")


if __name__ == "__main__":
    main()
