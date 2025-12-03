# KOA Framework Examples

Este diretório contém exemplos do KOA Framework.

## 🌟 Exemplo Principal

### `complete_onboarding_example.py` - **COMECE AQUI**

Exemplo completo do pipeline de onboarding com 6 variações:

```bash
python examples/complete_onboarding_example.py
```

**Exemplos incluídos:**
1. ✅ Pipeline completo básico
2. 🔧 Execução parcial (até etapa específica)
3. 🗄️ Com Neo4j como backend
4. 🤖 Com LLM local
5. 💬 Uso interativo com clarificação
6. 📊 Inspeção de artefatos

## 🚀 Uso Rápido

### Pipeline Completo

```python
from koa_framework.pipelines import create_pipeline

# Criar pipeline
pipeline = create_pipeline(
    input_dir="./contratos",
    output_dir="./output",
    competency_questions_file="./questions.txt"
)

# Executar
result = pipeline.run()

# Usar query engine
response = result.query_engine.query("Qual o valor?")
```

### Execução Parcial

```python
# Executar apenas até Bootstrap (etapa 2)
result = pipeline.run_partial(until_step=2)
print(f"Bootstrap: {result.ontology_bootstrap_file}")
```

### Com Backend Customizado

```python
from koa_framework.persistence.neo4j_persister import Neo4jPersister
from koa_framework.pipelines import CompleteOnboardingPipeline

neo4j = Neo4jPersister(uri="bolt://localhost:7687", ...)

pipeline = CompleteOnboardingPipeline(
    input_dir="./docs",
    output_dir="./out",
    competency_questions_file="./questions.txt",
    persister=neo4j
)

result = pipeline.run()
```

## 📚 Pipeline Completo

O `CompleteOnboardingPipeline` executa todas as 6 etapas dos notebooks:

| Etapa | Notebook | Descrição |
|-------|----------|-----------|
| 1 | Notebook 1 | Onboarding inicial - extração de documentos |
| 2 | Notebook 2 | Bootstrap da ontologia (TBox OWL) |
| 3 | Notebook 3 | Onboarding guiado pelo bootstrap |
| 4 | Notebook 4 | Unpacking semântico (estruturar perguntas) |
| 5 | Notebook 5 | Ponte semântica (mapear para ontologia) |
| 6 | Notebook 6 | Query engine com clarificação |

## 📁 Estrutura

```
examples/
├── README.md                          # Este arquivo
├── complete_onboarding_example.py    # Exemplo principal ⭐
├── local_llm_demo.py                 # Configuração de LLM local
└── demos/                            # Demos legados (referência)
    ├── legacy_demo_pipeline.py
    └── legacy_demo_end_to_end.py
```

## 🔧 Recursos Avançados

### Sistema de Clarificação

```python
# Após executar pipeline
result = pipeline.run()

# Verificar se query precisa clarificação
if result.clarification_engine.needs_clarification("Qual o valor?"):
    questions = result.clarification_engine.generate_clarification_questions(
        "Qual o valor?"
    )
    print(questions)  # ["Valor de qual contrato?", "Valor total ou mensal?"]
```

### Inspeção de Resultados

```python
result = pipeline.run()

print(f"Documentos processados: {result.documents_processed}")
print(f"Perguntas de competência: {result.competency_questions_count}")
print(f"Modelos Prolog: {len(result.prolog_models)}")
print(f"Ontology Bootstrap: {result.ontology_bootstrap_file}")
```

## 💡 Dicas

1. **Execute o exemplo completo**: `python examples/complete_onboarding_example.py`
2. **Use `run_partial()`**: Para testar etapas individuais
3. **Customize o persister**: Para usar Neo4j, PostgreSQL, etc.
4. **Ative LLM local**: Com `use_local_llm=True`

## 🆘 Ajuda

```python
from koa_framework.pipelines import CompleteOnboardingPipeline
help(CompleteOnboardingPipeline)

from koa_framework.pipelines import create_pipeline
help(create_pipeline)
```

## Main Demo

### `complete_pipeline_demo.py`

The primary demonstration that showcases all pipeline capabilities. This consolidates and replaces the old `demo_pipeline.py` and `demo_end_to_end.py`.

**Features demonstrated:**

1. **Basic Pipeline** (Notebook 1 approach)
   - Document onboarding
   - Ontology bootstrap creation
   - Semantic requirements unpacking
   - Semantic bridge generation
   - Query engine initialization

2. **Pipeline with Semantic Refinement** (Notebook 1 - Two Stage)
   - Base ontology generation
   - Semantic rules application
   - Refined ontology output

3. **Bootstrap-Guided Pipeline** (Notebook 3 approach)
   - Bootstrap ontology creation from sample
   - Using bootstrap to guide subsequent onboarding
   - Consistent schema enforcement

4. **Query with Clarification** (Notebook 6 approach)
   - Ambiguity detection
   - Clarification question generation
   - Query refinement

**Usage:**

```bash
python examples/complete_pipeline_demo.py
```

This will:
- Create a `demo_data/` directory
- Generate sample contract documents
- Run all pipeline variations
- Demonstrate the clarification engine

## Other Examples

### `local_llm_demo.py`

Demonstrates using local LLM models instead of cloud APIs.

### Legacy Demos (demos/ subdirectory)

These are preserved for reference but have been replaced by `complete_pipeline_demo.py`:

- `legacy_demo_pipeline.py` - Old pipeline demonstration
- `legacy_demo_end_to_end.py` - Old end-to-end flow

## Creating Custom Pipelines

To create your own pipeline:

```python
from koa_framework.pipeline import Box, Pipeline
from koa_framework.pipeline.jobs import (
    OnboardingJob,
    OntologyBootstrapJob,
    SemanticUnpackingJob,
    SemanticBridgeJob,
    QueryEngineJob
)
from koa_framework.persistence.prolog_persister import PrologPersister

# Create persister
persister = PrologPersister(output_dir="./my_output")

# Define jobs
jobs = [
    OnboardingJob(input_dir="./my_documents", persister=persister),
    OntologyBootstrapJob(output_dir="./my_ontology"),
    # ... add more jobs
]

# Run pipeline
pipeline = Pipeline(jobs=jobs)
box = Box()
result = pipeline.run(box)
```

## Available Jobs

All jobs are in `koa_framework.pipeline.jobs`:

- **OnboardingJob**: Extract knowledge from documents
- **BootstrapGuidedOnboardingJob**: Extract with schema guidance
- **SemanticRefinementJob**: Apply semantic rules
- **OntologyBootstrapJob**: Create ontology schema
- **SemanticUnpackingJob**: Parse competency questions
- **SemanticBridgeJob**: Map questions to ontology
- **QueryEngineJob**: Initialize query capabilities

## Persistence Options

The pipeline supports multiple persistence backends:

- **PrologPersister**: Store as Prolog files (fully implemented)
- **Neo4jPersister**: Store in Neo4j graph database (placeholder)

To switch between them, just pass a different persister to the jobs:

```python
from koa_framework.persistence.neo4j_persister import Neo4jPersister

neo4j_persister = Neo4jPersister(
    uri="bolt://localhost:7687",
    user="neo4j",
    password="password"
)

job = OnboardingJob(input_dir="./docs", persister=neo4j_persister)
```
