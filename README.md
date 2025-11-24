# KOA Framework 🧠

**KnowOntoAsk** - Framework para Knowledge Ontology e Question Answering com LLMs.

## 🎯 Visão Geral

KOA Framework combina **ontologias** (Prolog e Neo4j) com **LLMs** para criar sistemas de Q&A semânticos sobre domínios específicos.

### Módulos Principais

```
koa_framework/
├── ingestion/        # ETL de documentos (PDF → texto)
├── onboarding/       # Geração de ontologias Prolog via LLM
├── competency/       # Perguntas de competência e enriquecimento
├── prolog/          # Motor Prolog e execução
├── graph/           # 🆕 Graph databases (Neo4j) com ontologias semânticas
├── query/           # Busca híbrida e refinamento de queries
└── config/          # Configurações e settings
```

## 🚀 Quick Start

### Instalação

```bash
pip install -e .
```

### Uso Básico

#### 1. Com Prolog (tradicional)

```python
from koa_framework import PrologEngine, OntologyGenerationAgent

# Gera ontologia Prolog usando Gemini API
agent = OntologyGenerationAgent(use_local_llm=False)
ontology = agent.generate_from_text("Seu documento aqui...")

# OU usando LLM local (offline, gratuito, lento)
agent_local = OntologyGenerationAgent(use_local_llm=True)
ontology = agent_local.generate_from_text("Seu documento aqui...")

# Executa queries
engine = PrologEngine()
engine.load_knowledge_base(ontology)
results = engine.query("beneficia(X, meio_ambiente)")
```

#### 2. Com Neo4j (novo! 🆕)

```python
from koa_framework.graph import (
    Neo4jEngine, 
    SemanticGraphBuilder, 
    SemanticQueryEngine,
    create_local_llm_discover_function  # 🆕 LLM Local
)

# Conecta ao Neo4j
engine = Neo4jEngine()

# Opção A: Gemini API (rápido)
def my_gemini_function(concepts, area=None):
    # Sua função que chama Gemini...
    return relationships

# Opção B: LLM Local (offline, lento) 🆕
llm_discover_func = create_local_llm_discover_function(force_cpu=True)

# Constrói ontologia semântica
builder = SemanticGraphBuilder(
    engine=engine,
    llm_discover_func=llm_discover_func  # Gemini OU Local
)

builder.add_document(
    doc_id="art_123",
    titulo="Deep Learning Applications",
    conceitos=["deep_learning", "computer_vision"]
)

# Descobre relacionamentos via LLM (local ou remoto)
builder.discover_relations(conceitos=["deep_learning", "ai", "ml"])

# Busca semântica
query_engine = SemanticQueryEngine(engine)
results = query_engine.search_semantic("machine_learning", max_depth=2)
```

## 📦 Módulos Detalhados

### Graph Module (Neo4j) 🆕

Novo módulo para ontologias semânticas em graph databases:

- **Neo4jEngine**: Motor de execução para Neo4j
- **SemanticGraphBuilder**: Construção de ontologias com descoberta genérica de relacionamentos via LLM
- **SemanticQueryEngine**: Busca semântica explorando relacionamentos

**Características**:
- ✅ Relacionamentos descobertos **livremente** pelo LLM (não pré-definidos)
- ✅ Escalável para milhões de conceitos
- ✅ Visualização nativa (Neo4j Browser)
- ✅ Queries Cypher otimizadas

[Ver documentação completa →](koa_framework/graph/README.md)

### Prolog Module

Motor de inferência lógica:

- **PrologEngine**: Execução de queries Prolog
- **OntologyGenerationAgent**: Geração de ontologias via LLM
- **SemanticRefinementAgent**: Refinamento semântico

### Query Module

Busca híbrida e refinamento:

- **IntentRefinementLLM**: Refinamento de intenção de busca
- **HybridQueryEngine**: Combina Prolog/Neo4j com dados estruturados
- **SemanticSearchEngine**: Busca semântica genérica

## 🎓 Exemplos

### Demo Graph Module

```bash
cd KOA_Framework
python demo_graph.py
```

### Demo Completo (Prolog + Query)

```bash
python demo_end_to_end.py
```

## 📊 Comparação: Prolog vs Neo4j

| Aspecto | Prolog | Neo4j |
|---------|--------|-------|
| Tipo | Lógico | Grafo |
| Escalabilidade | ~10K fatos | Milhões |
| Relacionamentos | Pré-definidos | Descobertos dinamicamente |
| Visualização | Difícil | Nativa |
| Performance Inferência | Ótima | Boa |
| Performance Queries | Média | Excelente |

**Recomendação**: Use Neo4j para ontologias grandes com muitos relacionamentos, use Prolog para regras lógicas complexas.

## 🔧 Configuração

### Variáveis de Ambiente

```bash
# LLM (Gemini)
export GOOGLE_API_KEY="your_key"

# Neo4j
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="your_password"
```

### Dependencies

```bash
pip install -r requirements.txt
```

Principais:
- `neo4j>=5.0.0` - Driver Neo4j
- `google-generativeai` - Gemini API
- `swiplserver` - Prolog engine

## 📚 Documentação

- [Framework Documentation](framework_documentation.md)
- [Technical Spec](koa_framework_technical_spec.md)
- [Graph Module README](koa_framework/graph/README.md)
- [Installation Guide](INSTALL.md)
- [Changelog](CHANGELOG_FRAMEWORK.md)

## 🤝 Casos de Uso

### 1. Pesquisa Acadêmica

```python
# Ontologia de artigos científicos
builder.add_document(
    doc_id="phd_thesis_123",
    titulo="Deep Reinforcement Learning",
    conceitos=["rl", "deep_learning", "ai"]
)

# Busca semântica expandida
results = query_engine.search_semantic("ai", max_depth=2)
# Encontra artigos sobre RL, DL, ML, etc.
```

### 2. Análise de Sustentabilidade

```python
# Descobre relacionamentos ambientais
builder.discover_relations([
    "sustentabilidade", "energia_renovavel",
    "biodiversidade", "economia_circular"
])

# Busca encontra artigos relacionados via PRESERVA, BENEFICIA, etc.
```

### 3. Knowledge Graph Corporativo

```python
# Ontologia de documentos internos
# Relacionamentos: HIERARQUIA, PROCESSO, RESPONSAVEL, etc.
```

## 🎯 Roadmap

- [x] Módulo Prolog
- [x] Módulo Graph (Neo4j)
- [x] Descoberta genérica de relacionamentos via LLM
- [ ] Suporte a outros LLMs (OpenAI, Claude)
- [ ] Visualização interativa de grafos
- [ ] Integração com bases vetoriais (RAG)
- [ ] API REST

## 📝 License

MIT License - Ver arquivo LICENSE

## 👥 Contribuindo

Pull requests são bem-vindos! Ver [CONTRIBUTING.md](CONTRIBUTING.md)

## 📧 Contato

- Issues: [GitHub Issues](https://github.com/TreeTechDev/quempuc/issues)
- Docs: [Framework Documentation](framework_documentation.md)
