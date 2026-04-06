# KOA Framework - Configuração e Arquitetura

## 📋 Índice

- [Visão Geral](#visão-geral)
- [Princípios SOLID](#princípios-solid)
- [Configuração](#configuração)
- [Sistema de Prompts](#sistema-de-prompts)
- [Uso](#uso)

## 🎯 Visão Geral

O KOA Framework segue os princípios SOLID para manter o código limpo, manutenível e extensível:

- **Single Responsibility**: Cada classe tem uma única responsabilidade
- **Open/Closed**: Extensível sem modificar código existente
- **Liskov Substitution**: Componentes podem ser substituídos
- **Interface Segregation**: Interfaces específicas e coesas
- **Dependency Inversion**: Depende de abstrações, não de implementações concretas

## 🏗️ Princípios SOLID Aplicados

### 1. Single Responsibility Principle (SRP)

**Problema Anterior**: Configurações hardcoded espalhadas pelo código

**Solução**: Classes especializadas com responsabilidades únicas

- **`KOAConfig`**: Gerencia TODAS as configurações
- **`PromptManager`**: Gerencia TODOS os prompts
- **`CompetencyGraphEnricher`**: Apenas enriquecimento por competency questions
- **`SemanticGraphBuilder`**: Apenas construção de grafo semântico

### 2. Open/Closed Principle (OCP)

**Extensibilidade sem modificação**:

```python
# Adicionar novo modelo LLM: apenas configure via env
KOA_OLLAMA_MODEL=llama3:70b

# Adicionar novos prompts: apenas crie arquivo template
templates/my_custom_prompt.txt

# Customizar comportamento: configure via env
KOA_TEMPERATURE=0.5
KOA_MAX_TOKENS=8000
```

### 3. Dependency Inversion Principle (DIP)

**Depende de abstrações**:

```python
# CompetencyGraphEnricher depende de PromptManager (abstração)
# não de strings hardcoded (implementação concreta)

enricher = CompetencyGraphEnricher(
    engine=engine,
    # Todas as configs opcionais - usa KOAConfig se omitidas
)
```

## ⚙️ Configuração

### Variáveis de Ambiente

Copie `.env.example` para `.env` e ajuste conforme necessário:

```bash
cp .env.example .env
```

### Categorias de Configuração

#### 🤖 LLM Configuration

```bash
# Escolha entre local (Ollama/HuggingFace) ou API externa
KOA_USE_LOCAL_LLM=true

# Escolha entre Ollama (GPU) ou HuggingFace (CPU/GPU)
KOA_USE_OLLAMA=true

# Modelos
KOA_OLLAMA_MODEL=qwen2.5:7b
KOA_HUGGINGFACE_MODEL=Qwen/Qwen2.5-3B-Instruct
```

#### 📊 Generation Parameters

```bash
# Controle de geração
KOA_TEMPERATURE=0.3        # 0.0-1.0 (baixo = determinístico)
KOA_MAX_TOKENS=4000        # Tokens máximos por resposta
```

#### 🔍 Semantic Discovery

```bash
# Controle de descoberta semântica
KOA_SEMANTIC_MIN_RELATIONS=5
KOA_SEMANTIC_IDEAL_RELATIONS=15
KOA_SEMANTIC_MIN_CONFIDENCE=0.7
KOA_SEMANTIC_MAX_CONFIDENCE=0.95
```

#### 📚 Competency Enrichment

```bash
# Processamento de produções
KOA_COMPETENCY_BATCH_SIZE=1      # Produções por batch
KOA_COMPETENCY_LIMIT=0           # 0 = todas
KOA_ABSTRACT_MAX_LENGTH=500      # Caracteres do abstract
```

#### 🗂️ Paths

```bash
# Caminhos customizados (opcionais)
KOA_COMPETENCY_QUESTIONS_PATH=/path/to/questions.txt
KOA_PROMPTS_DIR=/path/to/custom/prompts
```

#### 🚩 Feature Flags

```bash
# Habilitar/desabilitar funcionalidades
KOA_ENABLE_ABSTRACT_ENRICHMENT=true
KOA_ENABLE_ONTOLOGY_ENRICHMENT=true
KOA_ENABLE_PROLOG_GENERATION=true
KOA_ENABLE_NEO4J_SEMANTIC_GRAPH=true
KOA_ENABLE_COMPETENCY_ENRICHMENT=true
```

## 📝 Sistema de Prompts

### Arquitetura

```
koa_framework/
├── prompts/
│   ├── __init__.py
│   ├── prompt_manager.py      # Gerenciador de prompts
│   └── templates/             # Templates de prompts
│       ├── competency_system.txt
│       ├── competency_analysis.txt
│       ├── semantic_system.txt
│       └── semantic_discovery.txt
```

### Criando Prompts Customizados

#### 1. Via arquivo local

Crie seu template em `templates/my_prompt.txt`:

```
Você é um especialista em {domain}.
Analise: {content}

{instructions}
```

Use no código:

```python
prompt_manager = PromptManager()
prompt = prompt_manager.get_prompt(
    'my_prompt',
    domain='bioinformática',
    content='...',
    instructions='...'
)
```

#### 2. Via diretório customizado

```bash
# .env
KOA_PROMPTS_DIR=/meu/projeto/prompts
```

```
/meu/projeto/prompts/
├── competency_analysis.txt    # Sobrescreve padrão
└── custom_analysis.txt         # Novo prompt
```

### Variáveis nos Templates

Use `{variable_name}` para criar placeholders:

```
Analise {titulo} na área de {area}.
Abstract: {abstract_truncado}

Confiança mínima: {min_confidence}
```

**Nota**: Use `{{{{` e `}}}}` para literais de JSON nos templates.

## 🚀 Uso

### Básico (usa todas as configs do .env)

```python
from koa_framework.graph import Neo4jEngine, CompetencyGraphEnricher

engine = Neo4jEngine()
enricher = CompetencyGraphEnricher(engine=engine)

stats = enricher.enrich_from_productions()
```

### Customizado (sobrescreve configs específicas)

```python
enricher = CompetencyGraphEnricher(
    engine=engine,
    model_name="llama3:70b",        # Sobrescreve KOA_OLLAMA_MODEL
    questions_path="/custom/path",  # Sobrescreve path padrão
    use_ollama=True                 # Sobrescreve KOA_USE_OLLAMA
)

stats = enricher.enrich_from_productions(
    limit=100,          # Sobrescreve KOA_COMPETENCY_LIMIT
    batch_size=10       # Sobrescreve KOA_COMPETENCY_BATCH_SIZE
)
```

### Semantic Discovery

```python
from koa_framework.graph import create_local_llm_discover_function

# Usa todas as configs do .env
discover_func = create_local_llm_discover_function()

# Ou customiza
discover_func = create_local_llm_discover_function(
    model_name="qwen2.5:14b",
    use_ollama=True
)

relations = discover_func(
    conceitos=["machine learning", "neural networks"],
    area_conhecimento="AI"
)
```

## 📖 Exemplos de Configuração

### Desenvolvimento (rápido, local, CPU)

```bash
KOA_USE_LOCAL_LLM=true
KOA_USE_OLLAMA=false
KOA_HUGGINGFACE_MODEL=Qwen/Qwen2.5-3B-Instruct
KOA_FORCE_CPU=true
KOA_COMPETENCY_LIMIT=20
KOA_TEMPERATURE=0.1
```

### Produção (qualidade, GPU, completo)

```bash
KOA_USE_LOCAL_LLM=true
KOA_USE_OLLAMA=true
KOA_OLLAMA_MODEL=qwen2.5:14b
KOA_COMPETENCY_LIMIT=0
KOA_TEMPERATURE=0.3
KOA_MAX_TOKENS=8000
KOA_SEMANTIC_IDEAL_RELATIONS=20
```

### Teste (API externa, limitado)

```bash
KOA_USE_LOCAL_LLM=false
KOA_COMPETENCY_LIMIT=10
KOA_ENABLE_PROLOG_GENERATION=false
KOA_ENABLE_NEO4J_SEMANTIC_GRAPH=false
```

## 🔧 Troubleshooting

### Problema: "Template não encontrado"

**Solução**: Verifique se o arquivo existe em `koa_framework/prompts/templates/` ou no `KOA_PROMPTS_DIR`

### Problema: "Config não está sendo usada"

**Solução**: Verifique se passou parâmetro explícito que sobrescreve o env:

```python
# ❌ Sobrescreve env
enricher = CompetencyGraphEnricher(engine, model_name="fixed-model")

# ✅ Usa env
enricher = CompetencyGraphEnricher(engine)
```

### Problema: "Variável de ambiente não funciona"

**Solução**: Certifique-se que o `.env` está sendo carregado:

```python
from dotenv import load_dotenv
load_dotenv()  # Carrega .env
```

## 📚 Referências

- [Princípios SOLID](https://en.wikipedia.org/wiki/SOLID)
- [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [12 Factor App](https://12factor.net/)
