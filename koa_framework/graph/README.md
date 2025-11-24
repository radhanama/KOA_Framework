# KOA Framework - Graph Module

Módulo de suporte para **graph databases** (Neo4j) no KOA Framework, permitindo ontologias semânticas descobertas via LLM armazenadas em grafos.

## 🎯 Visão Geral

O módulo `graph` complementa o módulo `prolog` existente, oferecendo:

- **Neo4jEngine**: Motor de execução para Neo4j (queries Cypher, transações, índices)
- **SemanticGraphBuilder**: Construção de ontologias semânticas com LLM
- **SemanticQueryEngine**: Busca semântica explorando relacionamentos

## 🚀 Quick Start

```python
from koa_framework.graph import (
    Neo4jEngine,
    SemanticGraphBuilder,
    SemanticQueryEngine
)

# 1. Conecta ao Neo4j
engine = Neo4jEngine(uri="bolt://localhost:7687")

# 2. Cria builder
builder = SemanticGraphBuilder(
    engine=engine,
    llm_discover_func=my_llm_function  # Função que descobre relacionamentos
)

# 3. Adiciona documentos
builder.add_document(
    doc_id="art_123",
    titulo="Deep Learning Applications",
    conceitos=["deep_learning", "computer_vision", "neural_networks"],
    area_conhecimento="AI"
)

# 4. Descobre relacionamentos
relations = builder.discover_relations(
    conceitos=["deep_learning", "machine_learning", "ai"]
)

# 5. Busca semântica
query_engine = SemanticQueryEngine(engine)
results = query_engine.search_semantic("machine_learning", max_depth=2)
```

## 📦 Componentes

### Neo4jEngine

Motor de execução para Neo4j com funcionalidades:

```python
engine = Neo4jEngine()

# Executa query Cypher
results = engine.query("MATCH (c:Conceito) RETURN c LIMIT 5")

# Cria node
engine.create_node("Conceito", {"id": "ml", "nome": "Machine Learning"})

# Cria relacionamento
engine.create_relationship(
    "Conceito", "id", "deep_learning",
    "Conceito", "id", "machine_learning",
    "HIERARQUIA",
    rel_properties={"confianca": 0.95}
)

# Batch operations
engine.batch_create_nodes("Conceito", nodes_list, batch_size=1000)

# Índices
engine.create_index("Conceito", "id")
engine.create_constraint("Conceito", "id", "UNIQUE")

# Estatísticas
stats = engine.get_statistics()
print(f"Total nodes: {stats['total_nodes']}")
```

### SemanticGraphBuilder

Constrói ontologia semântica usando LLM:

```python
def my_llm_discover_func(conceitos, area=None):
    """Chama LLM (Gemini/GPT) para descobrir relacionamentos DINAMICAMENTE.
    
    A LLM tem liberdade total para criar tipos de relacionamento contextualmente
    apropriados - não há lista pré-definida.
    """
    prompt = f"""Analise estes conceitos e identifique relacionamentos semânticos:
    
    Conceitos: {', '.join(conceitos)}
    {f'Área: {area}' if area else ''}
    
    Crie tipos de relacionamento precisos e contextuais.
    Exemplos: FUNDAMENTA, APLICA, ESTUDA, MELHORA, etc.
    Seja criativo e preciso - não se limite a tipos genéricos.
    
    Retorne JSON: {{"relacoes": [{{"origem": "...", "destino": "...", 
                                     "tipo": "TIPO_DINAMICO", 
                                     "explicacao": "...", "confianca": 0.9}}]}}
    """
    
    response = gemini.generate(prompt)
    
    # Retorna lista de relacionamentos descobertos
    return [
        {
            'tipo': 'FUNDAMENTA_TEORICAMENTE',  # Tipo criado pela LLM
            'origem': 'neural_networks',
            'destino': 'deep_learning',
            'explicacao': 'Redes neurais fundamentam teoricamente o deep learning',
            'confianca': 0.95
        }
    ]

builder = SemanticGraphBuilder(
    engine=engine,
    llm_discover_func=my_llm_discover_func,
    batch_size=30  # Processa 30 conceitos por vez
)

# Adiciona documentos
builder.add_document(...)

# Descobre relacionamentos
relations = builder.discover_relations(conceitos)

# Descobre por área
relations_by_area = builder.discover_relations_by_area(
    areas=["AI", "Sustentabilidade"],
    limit_per_area=100
)

# Estatísticas
builder.print_statistics()

# Exporta para JSON
builder.export_to_json(Path("ontology.json"))
```

### SemanticQueryEngine

Busca semântica explorando relacionamentos:

```python
query_engine = SemanticQueryEngine(engine)

# Busca direta
results = query_engine.search_direct("machine_learning", limit=20)

# Busca semântica (cadeia de relacionamentos)
results = query_engine.search_semantic(
    conceito="meio_ambiente",
    max_depth=2,  # Explora até 2 níveis
    limit=50
)

for result in results:
    print(f"{result.titulo}")
    print(f"  Matched: {result.matched_concept}")
    print(f"  Type: {result.search_type}")
    print(f"  Chain: {' -> '.join(result.semantic_chain)}")

# Busca por tipo de relacionamento específico
results = query_engine.search_by_relation_type(
    conceito="sustentabilidade",
    relation_type="HIERARQUIA",
    direction="incoming"  # Conceitos que são tipos de sustentabilidade
)

# Explora conceitos relacionados
related = query_engine.get_related_concepts("deep_learning", limit=10)
for rel in related:
    print(f"{rel['conceito']} ({rel['tipo_relacao']}): {rel['explicacao']}")

# Explora rede semântica
network = query_engine.explore_concept_network("ai", depth=2)
# Retorna {'nodes': [...], 'edges': [...]} para visualização
```

## 🔍 Descoberta Genérica de Relacionamentos

O framework **NÃO limita** os tipos de relacionamentos. O LLM descobre livremente:

```python
# Tipos descobertos DINAMICAMENTE pelo LLM (exemplos contextuais):
# A LLM cria os tipos mais adequados para cada domínio - não há lista pré-definida

# Exemplos de relacionamentos que a LLM pode descobrir:
- FUNDAMENTA: "X fundamenta teoricamente Y"
- APLICA: "X é aplicado para resolver Y"
- ESTUDA: "X estuda aspectos de Y"
- MELHORA: "X melhora a performance de Y"
- DEPENDE_DE: "X depende tecnicamente de Y"
- COMPLEMENTA: "X complementa funcionalmente Y"
- SUBSTITUI: "X pode substituir Y em certos contextos"
- INSPIRA: "X inspira o desenvolvimento de Y"
# ... e QUALQUER outro tipo que a LLM julgue relevante e preciso

# O framework NÃO limita os tipos - a LLM tem liberdade total
```

Os tipos são **normalizados automaticamente** para padrão Neo4j:

```python
"fundamenta teoricamente" -> FUNDAMENTA_TEORICAMENTE
"é aplicado em" -> E_APLICADO_EM  
"melhora performance" -> MELHORA_PERFORMANCE
```

**Vantagens da Descoberta Dinâmica:**
- ✅ Tipos contextualmente precisos para cada domínio
- ✅ Vocabulário adaptado ao corpus específico
- ✅ Relacionamentos emergentes não previstos
- ✅ Sem limitações artificiais

## 📊 Modelo de Dados Neo4j

### Nodes

```cypher
// Conceito
(:Conceito {
    id: "machine_learning",
    nome: "Machine Learning",
    frequencia: 150
})

// Produção (artigo/documento)
(:Producao {
    ontologyId: "art_123",
    titulo: "Deep Learning Applications",
    abstract: "...",
    anoPublicado: 2023,
    tipo: "Artigo"
})

// Área de Conhecimento
(:AreaConhecimento {
    id: "AI"
})
```

### Relationships

```cypher
// Menção estrutural
(Producao)-[:MENCIONA {relevancia: 0.95}]->(Conceito)

// Pertence a área
(Conceito)-[:PERTENCE_A]->(AreaConhecimento)

// Relacionamentos semânticos (descobertos pelo LLM)
(Conceito)-[:HIERARQUIA {confianca: 0.9, explicacao: "..."}]->(Conceito)
(Conceito)-[:APLICACAO {confianca: 0.85, explicacao: "..."}]->(Conceito)
(Conceito)-[:CAUSALIDADE {confianca: 0.75, explicacao: "..."}]->(Conceito)
// ... qualquer tipo descoberto
```

## 🎓 Exemplo Completo

```python
from koa_framework.graph import Neo4jEngine, SemanticGraphBuilder, SemanticQueryEngine
import google.generativeai as genai

# Configura Gemini
genai.configure(api_key="YOUR_API_KEY")
model = genai.GenerativeModel("gemini-2.0-flash-exp")

def gemini_discover_relations(conceitos, area=None):
    """Descobre relacionamentos usando Gemini."""
    prompt = f"""
    Analise os seguintes conceitos da área {area or 'geral'}:
    {', '.join(conceitos)}
    
    Descubra relacionamentos semânticos entre eles.
    NÃO limite a tipos específicos - seja criativo e descubra novos tipos de relação.
    
    Retorne JSON array:
    [
        {{
            "tipo": "nome_do_tipo_de_relacao",
            "origem": "conceito_origem",
            "destino": "conceito_destino",
            "explicacao": "explicação clara",
            "confianca": 0.0-1.0
        }}
    ]
    """
    
    response = model.generate_content(prompt)
    return json.loads(response.text)

# Inicializa
engine = Neo4jEngine()
builder = SemanticGraphBuilder(
    engine=engine,
    llm_discover_func=gemini_discover_relations
)

# Adiciona artigos
articles = [
    {
        'doc_id': 'art_001',
        'titulo': 'Machine Learning Applications',
        'conceitos': ['machine_learning', 'deep_learning', 'ai']
    },
    # ... mais artigos
]

for article in articles:
    builder.add_document(**article)

# Descobre relacionamentos
builder.discover_relations_by_area(areas=["AI"], limit_per_area=100)

# Busca
query_engine = SemanticQueryEngine(engine)
results = query_engine.search_semantic("ai", max_depth=2, limit=20)

for result in results:
    print(f"{result.titulo} (via {result.matched_concept})")
```

## 🔧 Configuração

### Variáveis de Ambiente

```bash
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your_password"
```

### Instalação

```bash
# Instala dependências
pip install neo4j

# Ou adiciona ao requirements.txt do framework
echo "neo4j>=5.0.0" >> requirements.txt
```

## 📚 Comparação: Prolog vs Neo4j

| Aspecto | Prolog (tradicional) | Neo4j (novo) |
|---------|---------------------|--------------|
| Tipo de dados | Lógico/simbólico | Grafo |
| Escalabilidade | Limitada (~10K fatos) | Alta (milhões de nodes) |
| Queries | Predicados Prolog | Cypher |
| Visualização | Difícil | Nativa (Neo4j Browser) |
| Inferência | Regras lógicas | Traversal de grafo |
| Relacionamentos | Pré-definidos | Descobertos dinamicamente |
| Performance | Boa para lógica | Excelente para grafos |

## 🎯 Casos de Uso

### 1. Ontologia Semântica Acadêmica

```python
builder.add_document(
    doc_id="art_phd_123",
    titulo="Deep Reinforcement Learning",
    conceitos=["reinforcement_learning", "deep_learning", "ai"],
    area_conhecimento="Computer Science"
)
```

### 2. Busca Semântica Expandida

```python
# Busca "sustentabilidade" encontra também artigos relacionados através de
# relacionamentos descobertos dinamicamente pela LLM, como:
# - "energia renovável" (via PROMOVE ou FUNDAMENTA)
# - "biodiversidade" (via PROTEGE ou CONSERVA)
# - "economia circular" (via APLICA ou IMPLEMENTA)
# Os tipos exatos dependem do que a LLM descobrir no corpus específico
# - Artigos sobre "economia circular" (via APLICACAO)
results = query_engine.search_semantic("sustentabilidade", max_depth=2)
```

### 3. Descoberta de Expertise

```python
# Descobre expertise de um pesquisador via conceitos mencionados
conceitos_pesquisador = ["deep_learning", "nlp", "transformers"]
network = query_engine.explore_concept_network("deep_learning", depth=2)
# Visualiza rede de expertise
```

## 🚦 Demo

Execute a demo:

```bash
cd KOA_Framework
python demo_graph.py
```

## 📖 API Reference

Ver docstrings nos módulos:
- `koa_framework.graph.neo4j_engine`
- `koa_framework.graph.semantic_graph_builder`
- `koa_framework.graph.semantic_query_engine`

## 🤝 Integração com Prolog

O módulo `graph` **complementa** (não substitui) o Prolog:

```python
# Use Prolog para regras lógicas complexas
from koa_framework.prolog import PrologEngine

# Use Neo4j para ontologias semânticas grandes
from koa_framework.graph import Neo4jEngine

# Combine ambos conforme necessidade
prolog_engine = PrologEngine()
neo4j_engine = Neo4jEngine()
```

## 📝 License

Mesmo license do KOA Framework.
