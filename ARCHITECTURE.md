# KOA Framework - Clean Architecture

## 📐 Arquitetura do Framework (100% Domain-Agnostic)

O KOA Framework é completamente genérico e não contém nenhuma lógica específica de domínio.

### 🏗️ Módulos Core

```
koa_framework/
├── config/                    # Configuração genérica
│   ├── settings.py           # Settings base
│   └── koa_config.py         # Configuração KOA
│
├── ingestion/                 # Ingestão de dados
│   └── pdf_extractor.py      # Extração de PDF para texto
│
├── onboarding/                # Geração de ontologias
│   ├── ontology_generation.py      # Geração via LLM
│   ├── semantic_refinement.py      # Refinamento semântico
│   └── local_llm_adapter.py        # Adapter para LLM local
│
├── prolog/                    # Engine Prolog
│   ├── engine.py             # Executor Prolog
│   ├── repository.py         # Repositório de ontologias
│   └── llm_assistant.py      # Assistente LLM para Prolog
│
├── persistence/               # Camada de persistência
│   ├── persister.py          # Interface base (abstrata)
│   └── prolog_persister.py   # Persister para Prolog
│
├── pipeline/                  # Arquitetura de Pipeline
│   ├── box.py                # Container de dados
│   ├── job.py                # Job abstrato
│   ├── pipeline.py           # Executor de pipeline
│   └── jobs/                 # Jobs específicos
│       ├── onboarding_job.py
│       ├── ontology_bootstrap_job.py
│       ├── semantic_unpacking_job.py
│       ├── semantic_bridge_job.py
│       ├── semantic_refinement_job.py
│       ├── query_engine_job.py
│       └── bootstrap_guided_onboarding_job.py
│
├── pipelines/                 # Pipelines completos
│   └── complete_onboarding_pipeline.py
│
├── prompts/                   # Prompts genéricos (inglês)
│   ├── prompt_manager.py     # Gerenciador de prompts
│   └── templates/            # Templates genéricos
│       ├── competency_analysis.txt
│       ├── competency_system.txt
│       ├── semantic_discovery.txt
│       └── semantic_system.txt
│
└── query/                     # Engine de queries
    ├── intent_refinement.py  # Refinamento de intent
    ├── hybrid_engine.py      # Engine híbrido
    └── clarification_engine.py
```

## 🎯 O que NÃO está no framework

### ❌ Removido (específico de domínio)

- **`competency/`** - Módulo completo removido
  - Específico de competency questions acadêmicas
  - Movido para QuemPUC

- **`graph/`** - Módulo completo removido
  - Neo4j é tecnologia específica, não core
  - Competency enrichment é abordagem específica
  - Movido para QuemPUC

- **`persistence/neo4j_persister.py`** - Removido
  - Era apenas um placeholder vazio (TODO)
  - Não implementado, não usado

- **Jobs específicos** - Removidos
  - `neo4j_enrichment_job.py`
  - `prolog_enrichment_job.py`
  - `competency_enrichment_job.py`
  - Específicos de implementação Neo4j/Competency Questions

- **Demos domain-specific** - Removidos
  - `demo_graph.py`
  - `examples/demos/legacy_*`
  - Exemplos acadêmicos específicos

## ✅ O que permanece (genérico)

### Jobs Genéricos

Todos os jobs em `pipeline/jobs/` são genéricos:

- **OnboardingJob**: Geração de ontologia a partir de documentos
- **OntologyBootstrapJob**: Criação de schema de ontologia
- **SemanticUnpackingJob**: Parse de competency questions (texto → YAML)
- **SemanticBridgeJob**: Ponte semântica entre questões e ontologia
- **SemanticRefinementJob**: Refinamento com regras semânticas
- **QueryEngineJob**: Inicialização de engine de queries
- **BootstrapGuidedOnboardingJob**: Onboarding guiado por bootstrap

### Persisters Genéricos

- **Persister** (abstrato): Interface genérica
- **PrologPersister**: Implementação Prolog (tecnologia core do KOA)

### Prompts Genéricos

Todos em **inglês**, com terminologia genérica:
- "documents" (não "artigos acadêmicos")
- "entities" (não "Professor")
- "concepts" (não "Área de Conhecimento")

## 🏛️ Princípios da Arquitetura

### 1. **Domain-Agnostic Core**
O framework não conhece conceitos de nenhum domínio específico (acadêmico, contratos, etc.)

### 2. **Technology Choices at Instance Level**
- **Core**: Prolog (parte da filosofia KOA)
- **Optional**: Neo4j, outras graph DBs → implementar em instâncias

### 3. **Extension Points**
Instâncias podem estender:
- Jobs customizados
- Persisters adicionais
- Prompts específicos de domínio
- Ontologias de domínio

### 4. **Clean Interfaces**
- `Job` (abstrato)
- `Persister` (abstrato)
- `Pipeline` (genérico)
- Sem dependências de tecnologias específicas

---

## 🚫 Regras de Herança (OBRIGATÓRIO)

### Regra 1 — Máximo 2 níveis de herança
```
✅ PERMITIDO:
    Job (abstrata)
    └── ConcreteJob (implementação)

✅ PERMITIDO:
    Job (abstrata)
    └── DomainBaseJob (abstrata com comportamento comum)
        └── ConcreteJob (implementação)

❌ PROIBIDO — 3 ou mais níveis:
    Job
    └── BaseJob
        └── MiddleJob
            └── ConcreteJob   ← viola a regra
```

### Regra 2 — Herança apenas para substituição polimórfica (is-a)
Use herança somente quando a subclasse **é** genuinamente do mesmo tipo e pode substituir o pai em qualquer contexto (Liskov Substitution Principle).

```python
# ✅ CORRETO — OnboardingJob IS-A Job
class OnboardingJob(Job):
    def validate(self, box): ...
    def execute(self, box): ...

# ❌ ERRADO — herança só para reaproveitar código
class OnboardingJob(RecordProcessingJob):  # viola: OnboardingJob não "é" um RecordProcessingJob
    pass
```

### Regra 3 — Código compartilhado → Composição
Quando dois jobs precisam do mesmo código auxiliar (ex: orquestração de registros, conexão com LLM), **não crie uma classe base**: crie um helper/dataclass e injete-o via composição.

```python
# ✅ CORRETO — composição
class OnboardingJob(Job):
    def __init__(self, llm_model, processor: RecordProcessor, ...):
        self._processor = processor   # helper injetado

    def execute(self, box):
        return self._processor.run(box, build_prompt=self._build_prompt)

# ❌ ERRADO — herança para compartilhamento de código
class OnboardingJob(RecordProcessingJob):   # herança só para reusar _process_all_records
    pass
```

### Regra 4 — Helpers reutilizáveis são funções ou dataclasses, não classes base
```python
# ✅ CORRETO
@dataclass
class EnrichmentDeps:
    engine: Neo4jEngine
    llm: SimpleLLMProvider
    stats: dict

def clean_llm_response(response: str) -> str: ...

# ❌ ERRADO
class BaseEnrichmentJob(Job):
    """Classe base só para guardar engine, llm e _clean_llm_response"""
    pass
```

### Resumo rápido

| Situação | Solução |
|---|---|
| Reutilizar código | Composição / função auxiliar |
| Mesma interface, comportamento diferente | Herança (máx. 2 níveis) |
| Estado compartilhado (engine, llm) | Dataclass injetada |
| Configuração de pipeline | Parâmetros no `__init__`, não herança |

---

## 📦 Uso em Instâncias

### QuemPUC (exemplo)

```
quempuc/
├── graph/                     # ← Módulo Neo4j (específico)
│   ├── neo4j_engine.py
│   ├── competency_enricher.py
│   └── ...
│
├── config/                    # ← Config acadêmica
│   └── koa_config.py
│
├── prompts/                   # ← Prompts em português
│   └── templates/            # "artigos acadêmicos", "Professor"
│
├── instances/                 # ← Implementações acadêmicas
│   ├── academic_enricher.py
│   ├── academic_graph_builder.py
│   └── academic_unified_enricher.py
│
└── KOA_Framework/             # ← Framework genérico
```

### Fluxo de Uso

1. **Framework fornece**: Base classes, pipeline, Prolog, LLM adapter
2. **Instância adiciona**: Domínio específico (Neo4j, prompts PT, conceitos)
3. **Instância estende**: Jobs customizados, enrichers específicos

## 📝 Convenções

### Nomenclatura
- Framework: Classes base com `Base*` ou abstratas
- Instâncias: Classes concretas com `{Domain}*` (ex: `Academic*`)

### Imports
- Framework importa apenas de si mesmo
- Instâncias importam do framework (unidirecional)
- Sem dependências circulares

### Configuração
- Framework: Variáveis de ambiente genéricas
- Instâncias: Variáveis específicas (ex: `KOA_PROMPTS_DIR`)

## 🎓 Exemplos

Exemplos genéricos estão em `examples/`:
- `pipeline_example.py` - Pipeline básico com Prolog
- Outros exemplos de uso do framework

Para exemplos acadêmicos → ver QuemPUC

---

**Resultado**: Framework limpo, organizado e 100% genérico ✨
