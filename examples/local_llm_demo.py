#!/usr/bin/env python3
"""
Exemplo de uso do KOA Framework com LLM Local.

Demonstra todo o fluxo:
1. Onboarding: texto → ontologia Prolog
2. Competency: enriquecimento via perguntas
3. Graph: construção de grafo semântico no Neo4j
"""

import sys
from pathlib import Path

# Adiciona KOA Framework ao path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root / "KOA_Framework"))
sys.path.insert(0, str(project_root))


def exemplo_onboarding():
    """Exemplo 1: Geração de ontologia Prolog com LLM local."""
    print("=" * 70)
    print("EXEMPLO 1: ONBOARDING - Texto → Ontologia Prolog")
    print("=" * 70)
    
    from koa_framework.onboarding import OntologyGenerationAgent
    
    # Texto de entrada (pode ser contrato, artigo, etc)
    texto = """
    Este artigo apresenta uma abordagem de Deep Learning para 
    Processamento de Linguagem Natural (NLP). Utilizamos arquitetura 
    Transformer com modelo BERT para análise semântica de textos em 
    português. Os resultados mostram melhoria de 15% em relação aos 
    métodos tradicionais de bag-of-words e word2vec.
    """
    
    # Opção 1: Gemini API (rápido, requer API key)
    print("\n🌐 Usando Gemini API...")
    try:
        agent_gemini = OntologyGenerationAgent(use_local_llm=False)
        ontology_gemini = agent_gemini.generate_from_text(texto)
        print("✅ Ontologia gerada com Gemini:")
        print(ontology_gemini[:500], "...")
    except Exception as e:
        print(f"⚠️  Gemini não disponível: {e}")
    
    # Opção 2: LLM Local (lento, totalmente offline)
    print("\n🤖 Usando LLM Local...")
    try:
        agent_local = OntologyGenerationAgent(
            use_local_llm=True,
            local_model_name="Qwen/Qwen2.5-7B-Instruct"
        )
        ontology_local = agent_local.generate_from_text(texto)
        print("✅ Ontologia gerada com LLM local:")
        print(ontology_local[:500], "...")
    except Exception as e:
        print(f"❌ Erro com LLM local: {e}")


def exemplo_competency():
    """Exemplo 2: Enriquecimento com perguntas de competência."""
    print("\n" + "=" * 70)
    print("EXEMPLO 2: COMPETENCY - Enriquecimento via Perguntas")
    print("=" * 70)
    
    from koa_framework.competency import CompetencyBasedEnricher
    
    # Ontologia base (gerada no exemplo anterior)
    base_ontology = """
% Fatos sobre o artigo
artigo(deep_learning_nlp, autores([joao, maria]), ano(2024)).
menciona(deep_learning_nlp, deep_learning).
menciona(deep_learning_nlp, nlp).
menciona(deep_learning_nlp, transformers).
menciona(deep_learning_nlp, bert).

% Resultados
resultado(deep_learning_nlp, melhoria(15, percent)).
compara_com(deep_learning_nlp, bag_of_words).
compara_com(deep_learning_nlp, word2vec).
"""
    
    # Perguntas de competência
    questions = [
        "Quais são as áreas de expertise demonstradas?",
        "Que metodologias são aplicadas?",
        "Quais conceitos fundamentam quais outros?",
        "Qual é a contribuição principal?"
    ]
    
    print("\n🤖 Enriquecendo ontologia com LLM local...")
    try:
        enricher = CompetencyBasedEnricher(
            use_local_llm=True,
            local_model_name="Qwen/Qwen2.5-7B-Instruct"
        )
        
        enriched = enricher.enrich(base_ontology, questions)
        print("✅ Ontologia enriquecida:")
        print(enriched[:800], "...")
        
    except Exception as e:
        print(f"❌ Erro: {e}")


def exemplo_graph():
    """Exemplo 3: Construção de grafo semântico no Neo4j."""
    print("\n" + "=" * 70)
    print("EXEMPLO 3: GRAPH - Grafo Semântico no Neo4j")
    print("=" * 70)
    
    from koa_framework.graph import (
        Neo4jEngine,
        SemanticGraphBuilder,
        create_local_llm_discover_function
    )
    
    try:
        # Conecta ao Neo4j
        print("\n📊 Conectando ao Neo4j...")
        engine = Neo4jEngine()
        print("✅ Conectado!")
        
        # Cria função de descoberta com LLM local
        print("\n🤖 Criando função de descoberta com LLM local...")
        discover_func = create_local_llm_discover_function(
            model_name="Qwen/Qwen2.5-7B-Instruct",
            force_cpu=True
        )
        
        # Cria builder
        builder = SemanticGraphBuilder(
            engine=engine,
            llm_discover_func=discover_func,
            batch_size=10  # Pequeno para teste
        )
        
        # Adiciona alguns documentos de exemplo
        print("\n📚 Adicionando documentos ao grafo...")
        
        builder.add_document(
            doc_id="art_001",
            titulo="Deep Learning for Natural Language Processing",
            conceitos=["deep_learning", "nlp", "transformers", "bert"],
            ano=2024
        )
        
        builder.add_document(
            doc_id="art_002",
            titulo="Machine Learning Applications in Computer Vision",
            conceitos=["machine_learning", "computer_vision", "cnn", "image_recognition"],
            ano=2024
        )
        
        print("✅ 2 documentos adicionados")
        
        # Descobre relacionamentos
        print("\n🔍 Descobrindo relacionamentos semânticos (pode demorar ~1min)...")
        
        conceitos = [
            "deep_learning", "machine_learning", "nlp", "computer_vision",
            "transformers", "bert", "cnn", "image_recognition"
        ]
        
        relations = builder.discover_relations(
            conceitos=conceitos,
            area_conhecimento="Ciência da Computação"
        )
        
        print(f"\n✅ Descobertos {len(relations)} relacionamentos:")
        for i, rel in enumerate(relations[:5], 1):  # Mostra primeiros 5
            print(f"  {i}. {rel.origem} --[{rel.tipo}]--> {rel.destino}")
            print(f"     Confiança: {rel.confianca}, Explicação: {rel.explicacao}")
        
        if len(relations) > 5:
            print(f"  ... e mais {len(relations) - 5} relacionamentos")
        
        # Estatísticas
        print("\n📊 Estatísticas do grafo:")
        stats = builder.get_statistics()
        builder.print_statistics()
        
        # Fecha conexão
        engine.close()
        
    except Exception as e:
        print(f"❌ Erro: {e}")
        import traceback
        traceback.print_exc()


def main():
    """Executa todos os exemplos."""
    print("\n" + "🧪 " * 25)
    print("EXEMPLOS: KOA Framework com LLM Local")
    print("🧪 " * 25)
    
    print("\n⚠️  AVISO:")
    print("  • LLM local é LENTO (~30-60s por operação)")
    print("  • Requer 31GB+ RAM")
    print("  • Primeira execução baixa modelo (~4.5GB)")
    print("\n  Para versão rápida, use Gemini API (requer GEMINI_API_KEY)")
    
    input("\nPressione ENTER para continuar...")
    
    # Exemplo 1: Onboarding
    exemplo_onboarding()
    
    # Exemplo 2: Competency
    # exemplo_competency()  # Descomente para testar
    
    # Exemplo 3: Graph
    # exemplo_graph()  # Descomente para testar (requer Neo4j)
    
    print("\n" + "=" * 70)
    print("✅ EXEMPLOS CONCLUÍDOS!")
    print("=" * 70)
    print("\nPara usar em produção:")
    print("  1. Configure GEMINI_API_KEY para usar Gemini (rápido)")
    print("  2. Ou use use_local_llm=True para LLM local (lento mas offline)")
    print("\nVeja mais em: docs/KOA_LOCAL_LLM_INTEGRATION.md")


if __name__ == "__main__":
    main()
