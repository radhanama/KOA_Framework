# KOA Framework 🧠

**KnowOntoAsk** - Framework para Knowledge Ontology e Question Answering com LLMs.

## 🎯 Visão Geral

KOA Framework é um **framework domain-agnostic** que combina **ontologias** (Prolog e Neo4j) com **LLMs** para criar sistemas de Q&A semânticos sobre domínios específicos.

O framework fornece abstrações genéricas, enquanto **instances** implementam a lógica específica de cada domínio (acadêmico, jurídico, etc).

### 🏗️ Arquitetura de Pipeline

O framework agora oferece uma **arquitetura de pipeline modular** que permite processar documentos através de múltiplas etapas configuráveis:

```
Documentos → Onboarding → Bootstrap → Guided → Grounding → Semantic → Bridge → Query
        ↓            ↓           ↓         ↓          ↓         ↓         ↓        ↓
    .txt/.pdf   Prolog/     TBox      Prolog/      JSON/     Prolog/   Bridge   Engine
                            Neo4j                  OWL/TTL      YAML      KB        Facts
```

#### Jobs Disponíveis

- **OnboardingJob**: Extrai conhecimento de documentos
- **OntologyBootstrapJob**: Cria schema ontológico
- **BootstrapGuidedOnboardingJob**: Extração guiada por schema
- **GenericOntologyGroundingJob**: Faz grounding em ontologias de domínio
- **PrepareCompetencyQuestionsJob**: Estrutura perguntas de competência
- **SemanticUnpackingJob**: Processa perguntas de competência
- **SemanticBridgeJob**: Mapeia perguntas para ontologia
- **ConcatenateArtifactsJob**: Consolida artefatos intermediários
- **KoaMergeKBJob**: Gera a KB final unificada
- **QueryEngineJob**: Inicializa motor de consultas

### 🏛️ Domain-Agnostic Architecture

**Core Framework** (`koa_framework/`): Fornece componentes genéricos reutilizáveis
**Instances** (`instances/`): Implementações específicas de domínio

```
KOA_Framework/
├── koa_framework/      # Core genérico (SEM lógica de domínio)
│   ├── graph/         # Graph operations (generic)
│   ├── query/         # Query engine (configurable)
│   └── config/        # Configuration (environment-based)
└── instances/         # Domain-specific implementations
    ├── academic/      # Domínio acadêmico (Produções, Professores)
    └── contracts/     # Domínio jurídico (Contratos, Cláusulas)
```

Ver `instances/README.md` para detalhes sobre criação de novas instances.

### Módulos Principais

```
koa_framework/
├── pipeline/         # 🆕 Sistema de pipeline modular
│   ├── jobs/        # Jobs individuais do pipeline
│   ├── box.py       # Container de dados entre jobs
│   └── pipeline.py  # Orquestrador de jobs
├── persistence/     # 🆕 Camada de persistência abstrata
│   ├── prolog_persister.py   # Persistência em Prolog
│   └── neo4j_persister.py    # Persistência em Neo4j
├── ingestion/        # ETL de documentos (PDF → texto)
├── onboarding/       # Geração de ontologias via LLM
├── competency/       # Perguntas de competência
├── prolog/          # Motor Prolog
├── graph/           # Graph databases (Neo4j) - Generic
├── query/           # 🆕 Busca híbrida + Clarification Engine
├── config/          # 🆕 Configuração baseada em environment
└── utils/           # 🆕 Utilitários (Prolog parser, etc.)
```

## 🚀 Quick Start

### Instalação

```bash
pip install -e .
```

### Pipeline Completo (Recomendado 🌟)

```python
from koa_framework.pipelines import create_pipeline

# Criar e executar pipeline completo
pipeline = create_pipeline(
    input_dir="./contratos",
    output_dir="./output",
    competency_questions_file="./questions.txt"
)

result = pipeline.run()

# Usar query engine
response = result.query_engine.query("Qual o valor do contrato?")
print(response)
```

### Pipeline Personalizado

```python
from koa_framework import Pipeline, Box
from koa_framework import OnboardingJob, OntologyBootstrapJob
from koa_framework.persistence import PrologPersister

# Criar persister
persister = PrologPersister(output_dir="./output")

# Definir jobs
jobs = [
    OnboardingJob(document_source=MyDocSource()),
    OntologyBootstrapJob()
]

# Criar e executar pipeline
pipeline = Pipeline(jobs=jobs)
box = Box(llm_model=llm, output_dir="./output")
result = pipeline.run(box)
```

## 🏢 Instâncias de Domínio

O KOA Framework separa código genérico de implementações específicas:

```
koa_framework/  → Framework genérico (domain-agnostic)
instances/      → Implementações de domínio (produção-ready)
examples/       → Tutoriais e demonstrações
```

### Instância de Contratos 📋

Implementação completa para análise de contratos públicos brasileiros:

```bash
# Executar pipeline de contratos
cd instances/contracts
python run_pipeline.py

# Opções disponíveis:
# 1. Pipeline completo (6 etapas)
# 2. Pipeline parcial (escolher etapas)
# 3. Apenas criar dados de exemplo
```

**Características:**
- ✅ Prompts otimizados para contratos brasileiros
- ✅ Conhecimento de Lei 8.666/93, Lei 14.133/2021, LGPD
- ✅ Formato brasileiro (CNPJ, R$, DD/MM/YYYY)
- ✅ 30 perguntas de competência pré-configuradas
- ✅ Pronto para produção

**Documentação:** Ver `instances/contracts/README.md`

### Criar Nova Instância

```bash
# 1. Criar estrutura
mkdir -p instances/my_domain

# 2. Usar template
cp -r instances/contracts/* instances/my_domain/

# 3. Customizar
# - config.py (configurações do domínio)
# - prompts.py (prompts específicos)
# - run_pipeline.py (workflow)

# 4. Executar
python instances/my_domain/run_pipeline.py
```

**Guia completo:** Ver `INSTANCES_GUIDE.md`

---
    ),
    SemanticBridgeJob(output_dir="./bridge"),
    QueryEngineJob()
]

# Executar pipeline
pipeline = Pipeline(jobs=jobs)
box = Box()
result = pipeline.run(box)

# Usar query engine
query_engine = result.artifacts['query_engine']
answer = query_engine.query("Qual é o número do contrato?")
```

### Uso Básico - Prolog (Legado)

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

### Uso Básico - Neo4j (novo! 🆕)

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

## ⚙️ Feature Flags - Configuração de Enriquecimento

O KOA Framework oferece diferentes módulos de enriquecimento que podem ser habilitados/desabilitados via variáveis de ambiente no arquivo `.env`:

### 📚 `KOA_ENABLE_ABSTRACT_ENRICHMENT`
**O que faz:** Enriquece abstracts de artigos científicos usando LLM  
**Como funciona:** Usa API externa (Gemini) para melhorar/gerar abstracts  
**Quando usar:** Quando artigos têm abstracts ruins ou ausentes  
**Requisitos:** API Key do Google Gemini  
**Exemplo de saída:** Abstract expandido com mais contexto e clareza

```python
# ANTES: "Estudo sobre IA"
# DEPOIS: "Este estudo investiga aplicações de Inteligência Artificial 
#          em processamento de linguagem natural, focando em modelos 
#          transformadores e suas implicações éticas..."
```

---

## 🔀 Unified Enrichment Flags (Nova Arquitetura)

Para simplificar o fluxo de enriquecimento o KOA Framework introduz duas flags principais
que substituem (e fazem alias para) várias flags legadas. Use estas sempre que possível.

- `KOA_ENABLE_NEO4J_ENRICHMENT` (bool)
    - Ativa o fluxo unificado de enriquecimento para Neo4j. Inclui: extração de conceitos,
        descoberta semântica entre conceitos e criação de relações guiadas por competency questions.
    - Substitui/engloba: `KOA_ENABLE_NEO4J_SEMANTIC_GRAPH`, `KOA_ENABLE_COMPETENCY_ENRICHMENT`,
        `KOA_ENABLE_SEMANTIC_ENRICHMENT`, `KOA_ENABLE_CONCEPT_EXTRACTION`.

- `KOA_ENABLE_PROLOG_ENRICHMENT` (bool)
    - Ativa o fluxo unificado de geração de ontologia Prolog (produção de fatos/regras
        com relacionamentos semânticos). Engloba a geração de Prolog a partir do grafo.
    - Substitui/engloba: `KOA_ENABLE_PROLOG_GENERATION`, `KOA_ENABLE_ONTOLOGY_ENRICHMENT`.

Compatibilidade: Os getters de configuração mantêm suporte às flags legadas, mas a
recomendação é migrar para as duas flags unificadas acima.

Exemplos rápidos:
```bash
# Rodar apenas enriquecimento Neo4j (recomendado)
export KOA_ENABLE_NEO4J_ENRICHMENT=true
export KOA_ENABLE_PROLOG_ENRICHMENT=false

# Gerar apenas Prolog
export KOA_ENABLE_PROLOG_ENRICHMENT=true
export KOA_ENABLE_NEO4J_ENRICHMENT=false
```

---

### 🎓 `KOA_ENABLE_ONTOLOGY_ENRICHMENT`
**O que faz:** Gera ontologia Prolog a partir de textos usando LLM  
**Como funciona:** Extrai fatos, regras e relacionamentos em formato Prolog  
**Quando usar:** Para raciocínio lógico e inferências formais  
**Requisitos:** LLM (Gemini ou local)  
**Exemplo de saída:**
```prolog
professor(joao, computacao).
especialista_em(joao, machine_learning).
trabalha_com(joao, deep_learning).
fundamenta(deep_learning, redes_neurais).
```

---

### 📝 `KOA_ENABLE_PROLOG_GENERATION`
**O que faz:** Converte conhecimento do Neo4j para base Prolog  
**Como funciona:** Traduz grafo Neo4j → fatos/regras Prolog  
**Quando usar:** Para queries lógicas complexas (herança, inferência)  
**Requisitos:** Neo4j rodando + dados carregados  
**Exemplo de saída:**
```prolog
% Fatos do grafo
area(computacao).
conceito(machine_learning).
pertence(machine_learning, computacao).

% Queries possíveis
?- pertence(X, computacao).
% X = machine_learning ; X = deep_learning ; ...
```

---

### 🕸️ `KOA_ENABLE_NEO4J_SEMANTIC_GRAPH`
**O que faz:** Constrói grafo semântico completo no Neo4j  
**Como funciona:** Cria nós (Conceitos, Autores, Áreas) e relacionamentos  
**Quando usar:** Para visualização e queries de grafo complexas  
**Requisitos:** Neo4j rodando  
**Exemplo de estrutura:**
```
(Professor:João) -[ESPECIALISTA_EM]-> (Conceito:IA)
(Conceito:IA) -[APLICA]-> (Conceito:Processamento_NLP)
(Artigo:Paper1) -[ABORDA]-> (Conceito:IA)
```

---

### 🎯 `KOA_ENABLE_COMPETENCY_ENRICHMENT` ⭐
**O que faz:** Enriquece grafo usando **Competency Questions** + LLM  
**Como funciona:**
1. Lê perguntas de competência (ex: "Quem trabalha com IA?")
2. Analisa artigos com LLM respondendo às perguntas
3. Cria relacionamentos **orientados pelas perguntas**

**Quando usar:** Para descobrir **relações focadas** (expertise, colaboração, domínio)  
**Requisitos:** Ollama/LLM + arquivo `competency_questions.txt`  
**Tipos de relação criados:**
- `DOMINA`: Autor domina conceito
- `ESPECIALISTA_EM`: Autor especialista em área
- `COLABORA_COM`: Autor colabora com autor
- `PERTENCE_A_DOMÍNIO`: Conceito pertence a área
- `RESOLVE`: Conceito resolve problema

**Exemplo:**
```cypher
// Baseado na pergunta "Quem é especialista em Machine Learning?"
(Prof:João) -[ESPECIALISTA_EM {confianca: 0.92}]-> (Area:Machine_Learning)

// Baseado na pergunta "Qual problema a IA resolve?"
(Conceito:IA) -[RESOLVE {confianca: 0.85}]-> (Problema:Classificacao_Imagens)
```

---

### 🔗 `KOA_ENABLE_SEMANTIC_ENRICHMENT` ⭐⭐
**O que faz:** Descobre **relações semânticas entre conceitos** usando LLM  
**Como funciona:**
1. Extrai todos os conceitos de um artigo
2. Pede ao LLM para identificar **relações semânticas** entre eles
3. Cria **rede rica de conceitos interconectados**

**Quando usar:** Para descobrir **redes conceituais** e **inferências semânticas**  
**Requisitos:** Ollama/LLM  
**Tipos de relação criados:**
- `FUNDAMENTA`: Conceito A é base teórica de B
- `APLICA`: A utiliza B na prática
- `MELHORA`: A otimiza B
- `ESTUDA`: A investiga B
- `RESOLVE`: A soluciona problema B
- `DEPENDE`: A requer B
- `RELACIONADO_A`: Relação genérica
- `HABILITA`: A possibilita B
- `COMPLEMENTA`: A complementa B
- `CAUSA`: A gera B
- Tipos customizados: `CONTRADIZ`, `VALIDA`, `ESTENDE`

**Exemplo (seu caso de uso!):**
```cypher
// Rede semântica de sustentabilidade
(Carro_Eletrico) -[APLICA]-> (Tecnologia_Sustentavel)
(Tecnologia_Sustentavel) -[HABILITA]-> (Preservacao_Ambiental)
(Preservacao_Ambiental) -[RELACIONADO_A]-> (Meio_Ambiente)
(Meio_Ambiente) -[DEPENDE]-> (Ecossistema)
(Ecossistema) -[CAUSA]-> (Biodiversidade)
(Carro_Eletrico) -[RESOLVE]-> (Emissao_Carbono)
```

---

### 🏷️ `KOA_ENABLE_CONCEPT_EXTRACTION`
**O que faz:** Extrai conceitos-chave de textos/artigos  
**Como funciona:** NLP ou LLM identifica termos importantes  
**Quando usar:** Para popular o grafo com conceitos iniciais  
**Requisitos:** Texto/abstract dos artigos  
**Exemplo de saída:**
```
Input: "Deep Learning aplicado a visão computacional..."
Output: [Deep Learning, Visão Computacional, Redes Neurais, CNN]
```

---

## 📊 Comparação: Competency vs Semantic Enrichment

| Aspecto | Competency Enrichment | Semantic Enrichment |
|---------|----------------------|---------------------|
| **Foco** | Responder perguntas específicas | Descobrir relações conceituais |
| **Input** | Competency questions | Lista de conceitos |
| **Relações** | Expertise, Colaboração, Domínio | Fundamenta, Aplica, Depende, etc. |
| **Conexões** | Autor ↔ Conceito ↔ Área | **Conceito ↔ Conceito** |
| **Uso** | "Quem trabalha com X?" | "Como X se relaciona com Y?" |
| **Exemplo** | João ESPECIALISTA_EM IA | IA FUNDAMENTA Machine_Learning |

---

## 🎯 Configuração Recomendada

### Para Descoberta de Redes Conceituais (seu caso!)
```bash
KOA_ENABLE_NEO4J_ENRICHMENT=true            # ✅ Enriquecimento Neo4j unificado (recomendado)
KOA_ENABLE_PROLOG_ENRICHMENT=false          # ❌ Desabilita geração Prolog
```

### Para Sistema Q&A com Prolog
```bash
KOA_ENABLE_PROLOG_ENRICHMENT=true           # ✅ Gera Prolog (unificado)
KOA_ENABLE_NEO4J_ENRICHMENT=false           # Opcional (se desejar separar)
```

### Para Análise de Expertise (colaboração acadêmica)
```bash
KOA_ENABLE_NEO4J_SEMANTIC_GRAPH=true        # ✅ Grafo
KOA_ENABLE_COMPETENCY_ENRICHMENT=true       # ✅ Foco em expertise
KOA_ENABLE_SEMANTIC_ENRICHMENT=false        # Não necessário
KOA_ENABLE_CONCEPT_EXTRACTION=true          # ✅ Conceitos
```

---

## 🎯 Roadmap

- [x] Módulo Prolog
- [x] Módulo Graph (Neo4j)
- [x] Descoberta genérica de relacionamentos via LLM
- [x] Competency-driven enrichment
- [x] Semantic enrichment (conceito ↔ conceito)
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
