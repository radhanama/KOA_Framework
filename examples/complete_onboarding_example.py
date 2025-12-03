"""
Exemplo Completo - KOA Framework Complete Onboarding Pipeline

Este exemplo demonstra o uso do pipeline completo de onboarding,
que executa todas as 6 etapas dos notebooks em sequência.
"""

from pathlib import Path
from koa_framework.pipelines import CompleteOnboardingPipeline, create_pipeline


def exemplo_basico():
    """Exemplo básico: executar pipeline completo"""
    
    print("=" * 60)
    print("EXEMPLO 1: Pipeline Completo Básico")
    print("=" * 60)
    
    # Criar pipeline
    pipeline = create_pipeline(
        input_dir="./data/contratos",
        output_dir="./data/output",
        competency_questions_file="./data/questions.txt"
    )
    
    # Executar
    result = pipeline.run()
    
    # Verificar resultado
    print("\n✅ Pipeline executado com sucesso!")
    print(result)
    
    # Usar query engine
    if result.query_engine:
        response = result.query_engine.query("Qual o valor do contrato?")
        print(f"\n🔍 Resposta: {response}")


def exemplo_execucao_parcial():
    """Exemplo: executar apenas até determinada etapa"""
    
    print("\n" + "=" * 60)
    print("EXEMPLO 2: Execução Parcial (até Bootstrap)")
    print("=" * 60)
    
    pipeline = create_pipeline(
        input_dir="./data/contratos",
        output_dir="./data/output",
        competency_questions_file="./data/questions.txt"
    )
    
    # Executar apenas até a etapa 2 (Bootstrap)
    result = pipeline.run_partial(until_step=2)
    
    print(f"\n✅ Bootstrap gerado: {result.ontology_bootstrap_file}")


def exemplo_com_neo4j():
    """Exemplo: usar Neo4j como backend de persistência"""
    
    print("\n" + "=" * 60)
    print("EXEMPLO 3: Pipeline com Neo4j")
    print("=" * 60)
    
    from koa_framework.persistence.neo4j_persister import Neo4jPersister
    
    # Configurar Neo4j
    neo4j = Neo4jPersister(
        uri="bolt://localhost:7687",
        user="neo4j",
        password="password"
    )
    
    # Criar pipeline com Neo4j
    pipeline = CompleteOnboardingPipeline(
        input_dir="./data/contratos",
        output_dir="./data/output",
        competency_questions_file="./data/questions.txt",
        persister=neo4j
    )
    
    result = pipeline.run()
    print("\n✅ Dados salvos no Neo4j!")


def exemplo_com_llm_local():
    """Exemplo: usar LLM local em vez de API"""
    
    print("\n" + "=" * 60)
    print("EXEMPLO 4: Pipeline com LLM Local")
    print("=" * 60)
    
    pipeline = CompleteOnboardingPipeline(
        input_dir="./data/contratos",
        output_dir="./data/output",
        competency_questions_file="./data/questions.txt",
        use_local_llm=True  # Usar LLM local
    )
    
    result = pipeline.run()
    print("\n✅ Pipeline executado com LLM local!")


def exemplo_interativo():
    """Exemplo: uso interativo com clarificação"""
    
    print("\n" + "=" * 60)
    print("EXEMPLO 5: Uso Interativo com Clarificação")
    print("=" * 60)
    
    # Executar pipeline
    pipeline = create_pipeline(
        input_dir="./data/contratos",
        output_dir="./data/output",
        competency_questions_file="./data/questions.txt"
    )
    
    result = pipeline.run()
    
    # Usar sistema de clarificação
    if result.clarification_engine:
        query = "Qual o valor?"
        
        # Verificar se precisa clarificação
        needs_clarification = result.clarification_engine.needs_clarification(query)
        
        if needs_clarification:
            questions = result.clarification_engine.generate_clarification_questions(query)
            print(f"\n🤔 Pergunta ambígua detectada!")
            print("Perguntas de esclarecimento:")
            for i, q in enumerate(questions, 1):
                print(f"  {i}. {q}")
            
            # Simular respostas
            answers = {
                questions[0]: "Contrato 048_2022"
            }
            
            # Refinar query
            refined = result.clarification_engine.refine_query_with_answers(query, answers)
            print(f"\n✨ Query refinada: {refined}")
            
            # Buscar com query refinada
            response = result.query_engine.query(refined)
            print(f"📄 Resposta: {response}")


def exemplo_inspecao_artefatos():
    """Exemplo: inspecionar artefatos gerados"""
    
    print("\n" + "=" * 60)
    print("EXEMPLO 6: Inspeção de Artefatos")
    print("=" * 60)
    
    pipeline = create_pipeline(
        input_dir="./data/contratos",
        output_dir="./data/output",
        competency_questions_file="./data/questions.txt"
    )
    
    result = pipeline.run()
    
    # Listar arquivos gerados
    print("\n📁 Arquivos gerados:")
    print(f"  - Ontology Bootstrap: {result.ontology_bootstrap_file}")
    print(f"  - Semantic Requirements: {result.semantic_requirements_file}")
    print(f"  - Semantic Bridge: {result.semantic_bridge_file}")
    
    print(f"\n📄 Modelos Prolog ({len(result.prolog_models)}):")
    for model in result.prolog_models:
        print(f"  - {Path(model).name}")
    
    # Estatísticas
    print(f"\n📊 Estatísticas:")
    print(f"  - Documentos processados: {result.documents_processed}")
    print(f"  - Perguntas de competência: {result.competency_questions_count}")


def setup_sample_data():
    """Criar dados de exemplo para testes"""
    
    data_dir = Path("./data")
    contratos_dir = data_dir / "contratos"
    output_dir = data_dir / "output"
    
    # Criar diretórios
    contratos_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Criar contrato de exemplo
    sample_contract = """
    CONTRATO 048/2022 - ETL
    
    OBJETO: Prestação de serviços de ETL
    CONTRATANTE: Empresa XYZ
    CONTRATADA: Tech Solutions LTDA
    VALOR: R$ 150.000,00
    PRAZO: 12 meses
    DATA DE INÍCIO: 01/01/2022
    
    CLÁUSULAS:
    1. Do Objeto: Desenvolvimento de pipeline ETL
    2. Do Valor: Pagamento mensal de R$ 12.500,00
    3. Do Prazo: 12 meses renováveis
    """
    
    (contratos_dir / "048_2022_ETL.txt").write_text(sample_contract)
    
    # Criar perguntas de competência
    questions = """
    1. Qual o valor do contrato?
    2. Qual o prazo de vigência?
    3. Quem é o contratante?
    4. Quem é a contratada?
    5. Qual o objeto do contrato?
    """
    
    (data_dir / "questions.txt").write_text(questions)
    
    print("✅ Dados de exemplo criados em ./data/")


if __name__ == "__main__":
    import sys
    
    # Criar dados de exemplo
    print("Preparando dados de exemplo...")
    setup_sample_data()
    
    # Menu de exemplos
    print("\n" + "=" * 60)
    print("KOA Framework - Exemplos de Pipeline Completo")
    print("=" * 60)
    print("\nEscolha um exemplo:")
    print("1. Básico - Pipeline completo")
    print("2. Execução parcial (até Bootstrap)")
    print("3. Com Neo4j")
    print("4. Com LLM local")
    print("5. Interativo com clarificação")
    print("6. Inspeção de artefatos")
    print("0. Executar todos")
    
    choice = input("\nOpção [0-6]: ").strip()
    
    if choice == "1":
        exemplo_basico()
    elif choice == "2":
        exemplo_execucao_parcial()
    elif choice == "3":
        exemplo_com_neo4j()
    elif choice == "4":
        exemplo_com_llm_local()
    elif choice == "5":
        exemplo_interativo()
    elif choice == "6":
        exemplo_inspecao_artefatos()
    elif choice == "0":
        exemplo_basico()
        exemplo_execucao_parcial()
        exemplo_inspecao_artefatos()
        print("\n✅ Todos os exemplos executados!")
    else:
        print("Opção inválida!")
        sys.exit(1)
