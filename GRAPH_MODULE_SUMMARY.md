# KOA Framework - Graph Module Update

## 📅 Data: 22/11/2025

## 🎯 Objetivo

Evoluir o KOA Framework para suportar **graph databases (Neo4j)** como alternativa/complemento ao Prolog, permitindo ontologias semânticas com descoberta genérica de relacionamentos via LLM.

## ✨ Novidades

### Módulo `graph` Adicionado

Novo módulo `koa_framework/graph/` com 3 componentes principais:

#### 1. **Neo4jEngine** (`neo4j_engine.py`)
Motor de execução para Neo4j:
- Execução de queries Cypher
- Criação de nodes e relacionamentos
- Batch operations (até 1000 items por batch)
- Índices e constraints
- Transações
- Estatísticas do grafo

```python
from koa_framework.graph import Neo4jEngine

engine = Neo4jEngine()
results = engine.query("MATCH (c:Conceito) RETURN c LIMIT 5")
engine.create_node("Conceito", {"id": "ml", "nome": "Machine Learning"})
stats = engine.get_statistics()
```

#### 2. **SemanticGraphBuilder** (`semantic_graph_builder.py`)
Construtor de ontologias semânticas usando LLM:
- Adiciona documentos e conceitos
- Descobre relacionamentos via LLM (genérico, não limitado a tipos pré-definidos)
- Processa em batches (padrão: 30 conceitos)
- Salva relacionamentos dinamicamente no Neo4j
- Exporta para JSON

```python
from koa_framework.graph import SemanticGraphBuilder

builder = SemanticGraphBuilder(
    engine=engine,
    llm_discover_func=my_gemini_function
)

builder.add_document(
    doc_id="art_123",
    titulo="Deep Learning",
    conceitos=["deep_learning", "ai"]
)

relations = builder.discover_relations(conceitos)
builder.print_statistics()
```

#### 3. **SemanticQueryEngine** (`semantic_query_engine.py`)
Motor de busca semântica em grafos:
- Busca direta por conceito
- Busca semântica (exploração de cadeia de relacionamentos)
- Busca por tipo de relacionamento específico
- Exploração de rede semântica

```python
from koa_framework.graph import SemanticQueryEngine

query_engine = SemanticQueryEngine(engine)

# Busca semântica com profundidade 2
results = query_engine.search_semantic("ai", max_depth=2)

# Busca por tipo específico
results = query_engine.search_by_relation_type(
    conceito="sustentabilidade",
    relation_type="HIERARQUIA"
)

# Explora rede
network = query_engine.explore_concept_network("deep_learning", depth=2)
```

## 🔑 Características Principais

### Descoberta Genérica de Relacionamentos

**Diferencial**: O LLM descobre tipos de relacionamento **livremente**, sem estar limitado a categorias pré-definidas.

Exemplos de tipos descobertos automaticamente:
- `HIERARQUIA`: "X é tipo de Y"
- `APLICACAO`: "X é aplicado em Y"
- `METODOLOGIA`: "X usa Y como metodologia"
- `CAUSALIDADE`: "X causa Y"
- `IMPACTO`: "X impacta Y"
- `BENEFICIA`: "X beneficia Y"
- `PRESERVA`: "X preserva Y"
- ... qualquer outro identificado pelo LLM

### Normalização Automática

Tipos de relacionamento são normalizados para o formato Neo4j:
- "hierarquia" → `HIERARQUIA`
- "tipo de" → `TIPO_DE`
- "aplicação prática" → `APLICACAO_PRATICA`

### Modelo de Dados

```cypher
// Nodes
(:Conceito {id, nome, frequencia})
(:Producao {ontologyId, titulo, abstract, anoPublicado, tipo})
(:AreaConhecimento {id})

// Relationships estruturais
(Producao)-[:MENCIONA {relevancia}]->(Conceito)
(Conceito)-[:PERTENCE_A]->(AreaConhecimento)

// Relationships semânticos (descobertos pelo LLM)
(Conceito)-[:{TIPO_DESCOBERTO} {confianca, explicacao}]->(Conceito)
```

## 📦 Arquivos Criados

```
KOA_Framework/
├── koa_framework/
│   └── graph/
│       ├── __init__.py
│       ├── neo4j_engine.py          (523 linhas)
│       ├── semantic_graph_builder.py (446 linhas)
│       ├── semantic_query_engine.py  (374 linhas)
│       └── README.md                 (documentação completa)
├── demo_graph.py                     (demo do módulo)
├── README.md                         (atualizado)
└── requirements.txt                  (adicionado neo4j>=5.0.0)
```

## 🔄 Arquivos Modificados

### `koa_framework/__init__.py`
Adicionado exports do módulo graph:
```python
from .graph import (
    Neo4jEngine,
    GraphQueryResult,
    SemanticGraphBuilder,
    SemanticRelation,
    SemanticQueryEngine,
    SemanticSearchResult,
)
```

## 🎯 Casos de Uso

### 1. Ontologia Acadêmica
```python
# Artigos científicos com relacionamentos semânticos
builder.discover_relations_by_area(areas=["AI", "Sustentabilidade"])
```

### 2. Busca Semântica Expandida
```python
# Busca "meio ambiente" encontra também artigos sobre
# energia renovável, biodiversidade, etc.
results = query_engine.search_semantic("meio_ambiente", max_depth=2)
```

### 3. Knowledge Graph Corporativo
```python
# Ontologia de processos, responsabilidades, hierarquias
builder.add_document(doc_id, titulo, conceitos, area_conhecimento)
```

## 📊 Comparação: Prolog vs Neo4j

| Aspecto | Prolog | Neo4j |
|---------|--------|-------|
| Escalabilidade | ~10K fatos | Milhões de nodes |
| Relacionamentos | Pré-definidos | Descobertos dinamicamente |
| Visualização | Difícil | Nativa (Neo4j Browser) |
| Performance queries | Média | Excelente |
| Inferência lógica | Excelente | Boa (via traversal) |

**Recomendação**: 
- Use **Neo4j** para ontologias grandes com muitos relacionamentos
- Use **Prolog** para regras lógicas complexas
- **Combine ambos** quando necessário

## 🚀 Como Usar

### Instalação

```bash
cd KOA_Framework
pip install -e .
```

### Demo

```bash
python demo_graph.py
```

### Exemplo Básico

```python
from koa_framework.graph import Neo4jEngine, SemanticGraphBuilder

def gemini_discover_relations(conceitos, area=None):
    # Implementar chamada ao Gemini
    # Ver demo_graph.py para exemplo
    pass

engine = Neo4jEngine()
builder = SemanticGraphBuilder(
    engine=engine,
    llm_discover_func=gemini_discover_relations
)

# Adiciona documentos
builder.add_document(...)

# Descobre relacionamentos
builder.discover_relations(conceitos)

# Estatísticas
builder.print_statistics()
```

## 🔧 Configuração

### Variáveis de Ambiente

```bash
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your_password"
export GOOGLE_API_KEY="your_gemini_key"
```

## 📚 Documentação

- [Graph Module README](koa_framework/graph/README.md) - Documentação completa
- [Demo Script](demo_graph.py) - Exemplo funcional
- [Framework README](README.md) - Visão geral atualizada

## ✅ Testes

Imports testados:
```bash
python -c "from koa_framework.graph import Neo4jEngine; print('OK')"
# Output: OK
```

## 🎓 Próximos Passos

1. Integrar com aplicação QuemPUC (já feito em `app/search_engines/koa/`)
2. Popular Neo4j com dados reais usando `semantic_ontology_builder.py`
3. Testar buscas semânticas em produção
4. Criar visualizações interativas
5. Benchmarks de performance

## 📝 Notas Técnicas

### Batch Processing
- Padrão: 30 conceitos por batch
- Evita timeout do LLM
- Processamento paralelo futuro

### Confiança dos Relacionamentos
- LLM retorna confiança (0.0-1.0)
- Usada para ranking de resultados
- Threshold configurável nas buscas

### Cypher Query Optimization
- Usa índices em `id` e `nome`
- DISTINCT para evitar duplicatas
- LIMIT para performance

## 🤝 Compatibilidade

- Python 3.8+
- Neo4j 5.0+
- Compatible com módulo Prolog existente
- Não quebra código existente

## 🎉 Conclusão

O KOA Framework agora suporta **duas engines** para ontologias:

1. **Prolog** - Inferência lógica, regras complexas
2. **Neo4j** - Grafos semânticos, descoberta dinâmica de relacionamentos

Ambas podem ser usadas separadamente ou em conjunto, dando flexibilidade total ao desenvolvedor.
