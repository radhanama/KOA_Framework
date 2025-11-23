#!/usr/bin/env python3
"""
Demo do módulo Graph do KOA Framework.

Demonstra uso do Neo4jEngine, SemanticGraphBuilder e SemanticQueryEngine.
"""

from koa_framework.graph import (
    Neo4jEngine,
    SemanticGraphBuilder,
    SemanticQueryEngine,
    SemanticRelation
)


def demo_llm_discover_relations(conceitos, area=None):
    """
    Mock da função LLM para descoberta de relacionamentos.
    
    Em produção, isso chamaria Gemini/GPT para descobrir relacionamentos.
    """
    # Exemplo de relacionamentos descobertos
    relations = []
    
    if "deep_learning" in conceitos and "neural_networks" in conceitos:
        relations.append({
            'tipo': 'hierarquia',
            'origem': 'neural_networks',
            'destino': 'deep_learning',
            'explicacao': 'Redes neurais são a base do deep learning',
            'confianca': 0.95
        })
    
    if "deep_learning" in conceitos and "machine_learning" in conceitos:
        relations.append({
            'tipo': 'hierarquia',
            'origem': 'deep_learning',
            'destino': 'machine_learning',
            'explicacao': 'Deep learning é um subcampo de machine learning',
            'confianca': 0.98
        })
    
    if "computer_vision" in conceitos and "deep_learning" in conceitos:
        relations.append({
            'tipo': 'aplicacao',
            'origem': 'deep_learning',
            'destino': 'computer_vision',
            'explicacao': 'Deep learning é amplamente aplicado em visão computacional',
            'confianca': 0.9
        })
    
    return relations


def main():
    print("\n" + "="*80)
    print("KOA FRAMEWORK - DEMO GRAPH MODULE")
    print("="*80)
    
    # 1. Inicializa engine
    print("\n1️⃣  Inicializando Neo4j Engine...")
    engine = Neo4jEngine()
    
    # Limpa database (cuidado em produção!)
    # engine.clear_database(confirm=True)
    
    # 2. Cria builder com função LLM mock
    print("\n2️⃣  Inicializando Semantic Graph Builder...")
    builder = SemanticGraphBuilder(
        engine=engine,
        llm_discover_func=demo_llm_discover_relations
    )
    
    # 3. Adiciona documentos
    print("\n3️⃣  Adicionando documentos...")
    
    builder.add_document(
        doc_id="art_001",
        titulo="Deep Learning for Computer Vision",
        conceitos=["deep_learning", "computer_vision", "neural_networks"],
        abstract="Este artigo explora aplicações de deep learning em visão computacional...",
        ano=2023,
        area_conhecimento="AI"
    )
    
    builder.add_document(
        doc_id="art_002",
        titulo="Introduction to Machine Learning",
        conceitos=["machine_learning", "deep_learning", "ai"],
        abstract="Uma introdução aos conceitos fundamentais de machine learning...",
        ano=2022,
        area_conhecimento="AI"
    )
    
    builder.add_document(
        doc_id="art_003",
        titulo="Neural Networks Architecture",
        conceitos=["neural_networks", "deep_learning", "architectures"],
        abstract="Discussão sobre arquiteturas de redes neurais modernas...",
        ano=2024,
        area_conhecimento="AI"
    )
    
    print("✅ 3 documentos adicionados")
    
    # 4. Descobre relacionamentos
    print("\n4️⃣  Descobrindo relacionamentos semânticos...")
    
    conceitos = [
        "deep_learning", "machine_learning", "neural_networks",
        "computer_vision", "ai", "architectures"
    ]
    
    relations = builder.discover_relations(conceitos, area_conhecimento="AI")
    
    print(f"✅ {len(relations)} relacionamentos descobertos")
    for rel in relations:
        print(f"  - {rel.origem} --[{rel.tipo}]--> {rel.destino} (confiança: {rel.confianca})")
    
    # 5. Estatísticas
    print("\n5️⃣  Estatísticas da ontologia:")
    builder.print_statistics()
    
    # 6. Busca semântica
    print("\n6️⃣  Realizando buscas semânticas...")
    
    query_engine = SemanticQueryEngine(engine)
    
    # Busca direta
    print("\n📋 Busca direta por 'deep_learning':")
    direct_results = query_engine.search_direct("deep_learning", limit=10)
    for i, result in enumerate(direct_results, 1):
        print(f"  {i}. {result.titulo} (relevance: {result.relevance})")
    
    # Busca semântica (com cadeia)
    print("\n🧠 Busca semântica por 'machine_learning' (max_depth=2):")
    semantic_results = query_engine.search_semantic("machine_learning", max_depth=2, limit=10)
    for i, result in enumerate(semantic_results, 1):
        chain_str = " -> ".join(result.semantic_chain) if result.semantic_chain else "direct"
        print(f"  {i}. {result.titulo}")
        print(f"     Tipo: {result.search_type}, Chain: {chain_str}")
    
    # Conceitos relacionados
    print("\n🔗 Conceitos relacionados a 'deep_learning':")
    related = query_engine.get_related_concepts("deep_learning", limit=10)
    for rel in related:
        print(f"  - {rel['conceito']} ({rel['tipo_relacao']}) - {rel['explicacao']}")
    
    # 7. Exploração de rede
    print("\n7️⃣  Explorando rede semântica...")
    network = query_engine.explore_concept_network("deep_learning", depth=2)
    print(f"  Nodes: {len(network['nodes'])}")
    print(f"  Edges: {len(network['edges'])}")
    
    # 8. Cleanup
    print("\n8️⃣  Fechando conexões...")
    builder.close()
    
    print("\n" + "="*80)
    print("✅ DEMO CONCLUÍDO")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
