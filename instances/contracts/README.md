# 📄 KOA Framework - Instância para Contratos

Esta instância do KOA Framework está configurada especificamente para análise de contratos, seguindo o fluxo conceitual completo do framework e suas etapas auxiliares de consolidação.

## 🎯 O que é?

Uma aplicação pronta para processar contratos usando o pipeline completo do KOA Framework:

1. **Onboarding** - Extrai conhecimento dos contratos em texto
2. **Bootstrap** - Cria ontologia OWL (TBox/schema)
3. **Onboarding Guiado** - Re-processa com estrutura consistente
4. **Grounding Ontológico** - Alinha o conteúdo a uma ontologia de domínio quando disponível
5. **Perguntas de Competência** - Estrutura as necessidades de informação
6. **Unpacking Semântico** - Extrai conceitos e relações semânticas
7. **Ponte Semântica** - Mapeia os conceitos à base de conhecimento
8. **Query Engine** - Sistema de perguntas e respostas

Na implementação completa, artefatos intermediários ainda podem ser consolidados por jobs de concatenação e merge antes da consulta final.

## 🚀 Início Rápido

### Opção 1: Script Python (Interativo)

```bash
python instances/contracts/run_pipeline.py
```

O script irá:
- ✅ Criar dados de exemplo automaticamente
- ✅ Configurar diretórios
- ✅ Oferecer opções de execução

### Opção 2: Jupyter Notebook (Passo a Passo)

```bash
jupyter notebook notebooks/7_KOA_Complete_Contracts_Pipeline.ipynb
```

O notebook permite:
- ✅ Executar célula por célula
- ✅ Visualizar resultados intermediários
- ✅ Testar queries interativamente

### Opção 3: Código Direto

```python
from koa_framework.pipelines import create_pipeline

pipeline = create_pipeline(
    input_dir="./data/contratos",
    output_dir="./data/modelos",
    competency_questions_file="./data/KOA_user_information_needs.txt",
    domain="contratos",
    language="pt-BR"
)

result = pipeline.run()
```

## 📁 Estrutura de Dados

### Entrada (Contratos)

```
data/contratos/
├── 048_2022_ETL.txt
├── 195_2022_SQL_SERVER.txt
├── 225_2024_AWS.txt
└── 278_2023_ORACLE.txt
```

Cada arquivo `.txt` contém um contrato em texto livre.

### Saída (Modelos e Ontologias)

```
data/modelos/
├── 048_2022_ETL_ontology.pl               # Modelo Prolog
├── 195_2022_SQL_SERVER_ontology.pl        # Modelo Prolog
├── 225_2024_AWS_ontology.pl               # Modelo Prolog
├── 278_2023_ORACLE_ontology.pl            # Modelo Prolog
├── koa_ontology_bootstrap.ttl             # Ontologia TBox (OWL)
├── koa_semantic_requirements.yml          # Perguntas estruturadas
└── KOA_semantic_bridge.ttl                # Ponte semântica
```

### Perguntas de Competência

```
data/KOA_user_information_needs.txt
```

Arquivo com perguntas que o sistema deve responder:
- Qual o valor do contrato?
- Qual a data de início?
- Quem é o contratante?
- etc.

## 📊 Exemplo de Uso

```python
from koa_framework.pipelines import create_pipeline

# 1. Criar pipeline
pipeline = create_pipeline(
    input_dir="./data/contratos",
    output_dir="./data/modelos",
    competency_questions_file="./data/questions.txt",
    domain="contratos",
    language="pt"
)

# 2. Executar todas as etapas
result = pipeline.run()

# 3. Ver estatísticas
print(f"Contratos processados: {result.documents_processed}")
print(f"Perguntas: {result.competency_questions_count}")

# 4. Fazer perguntas
response = result.query_engine.query("Qual o valor do contrato 048/2022?")
print(response)

# 5. Verificar clarificação
if result.clarification_engine.needs_clarification("Qual o valor?"):
    questions = result.clarification_engine.generate_clarification_questions(
        "Qual o valor?"
    )
    print(questions)  # ["Valor de qual contrato?", "Valor total ou mensal?"]
```

## 🎓 Tutoriais

### Tutorial 1: Processamento Básico

```python
# Criar dados de exemplo
from instances.contracts.run_pipeline import create_sample_data, setup_directories

setup_directories()
create_sample_data()

# Executar pipeline
from instances.contracts.run_pipeline import run_contracts_pipeline

result = run_contracts_pipeline()
```

### Tutorial 2: Execução Parcial

```python
from instances.contracts.run_pipeline import run_partial_pipeline

# Executar apenas até Bootstrap (etapa 2)
result = run_partial_pipeline(until_step=2)

# Verificar ontologia gerada
print(f"Ontologia: {result.ontology_bootstrap_file}")
```

### Tutorial 3: Query Interativo

```python
result = run_contracts_pipeline()

# Fazer várias perguntas
queries = [
    "Qual o valor do contrato?",
    "Quem é o contratante?",
    "Qual o prazo?",
    "Qual o objeto do contrato?"
]

for query in queries:
    print(f"Q: {query}")
    print(f"A: {result.query_engine.query(query)}\n")
```

## ⚙️ Configurações

### Usar LLM Local

```python
pipeline = create_pipeline(
    input_dir="./data/contratos",
    output_dir="./data/modelos",
    competency_questions_file="./data/questions.txt",
    use_local_llm=True  # Usar Ollama ou HuggingFace
)
```

### Usar Neo4j

```python
from koa_framework.persistence.neo4j_persister import Neo4jPersister

neo4j = Neo4jPersister(
    uri="bolt://localhost:7687",
    user="neo4j",
    password="password"
)

pipeline = create_pipeline(
    input_dir="./data/contratos",
    output_dir="./data/modelos",
    competency_questions_file="./data/questions.txt",
    persister=neo4j
)
```

### Configurar Domínio e Idioma

```python
pipeline = create_pipeline(
    input_dir="./data/contratos",
    output_dir="./data/modelos",
    competency_questions_file="./data/questions.txt",
    domain="legal_contracts",  # Customizar domínio
    language="en"              # Mudar idioma
)
```

## 📝 Contratos de Exemplo

O script cria automaticamente 4 contratos de exemplo:

1. **048/2022 - ETL** - Serviços de ETL (R$ 150.000)
2. **195/2022 - SQL Server** - Licenciamento (R$ 280.000)
3. **225/2024 - AWS** - Cloud Computing (R$ 500.000)
4. **278/2023 - Oracle** - Database + Consultoria (R$ 450.000)

Cada contrato inclui:
- Contratante e Contratada com CNPJ
- Objeto e valor
- Prazo e datas
- Cláusulas detalhadas

## 🔍 Perguntas de Competência

20 perguntas pré-configuradas:

- Valor total do contrato
- Datas (início, término)
- Partes (contratante, contratada)
- Objeto e escopo
- Condições de pagamento
- SLA e garantias
- Penalidades
- Conformidade (LGPD)

## 📚 Documentação

- **Pipeline**: `PIPELINE_CONSOLIDATION.md`
- **Exemplos**: `examples/README.md`
- **Testes**: `PIPELINE_TESTS.md`
- **Framework**: `README.md`

## 🛠️ Troubleshooting

### Erro: "No module named 'koa_framework'"

```bash
pip install -e .
```

### Erro: "Google API key not found"

Configure a API key:

```python
import os
os.environ["GOOGLE_API_KEY"] = "sua-api-key"
```

Ou use LLM local:

```python
pipeline = create_pipeline(..., use_local_llm=True)
```

### Erro: "Directory not found"

Execute primeiro:

```python
from examples.contracts_instance import setup_directories
setup_directories()
```

## 🎯 Casos de Uso

### 1. Análise de Portfolio de Contratos

```python
# Processar todos os contratos de uma pasta
result = run_contracts_pipeline()

# Ver estatísticas
print(f"Total de contratos: {result.documents_processed}")
print(f"Valor total: {sum_all_contract_values(result)}")
```

### 2. Due Diligence

```python
# Buscar informações específicas
queries = [
    "Quais contratos têm cláusulas de rescisão?",
    "Quais contratos estão próximos do vencimento?",
    "Quais contratos têm valor acima de R$ 200.000?"
]

for query in queries:
    print(result.query_engine.query(query))
```

### 3. Compliance e Auditoria

```python
# Verificar conformidade
compliance_queries = [
    "Quais contratos mencionam LGPD?",
    "Quais contratos têm cláusulas de penalidade?",
    "Quais contratos incluem SLA?"
]
```

## 🚀 Próximos Passos

1. ✅ Execute o exemplo básico
2. ✅ Adicione seus próprios contratos
3. ✅ Customize as perguntas de competência
4. ✅ Teste diferentes backends (Neo4j, PostgreSQL)
5. ✅ Integre com sua aplicação

## 📞 Suporte

- **Issues**: GitHub Issues
- **Documentação**: Ver pasta `docs/`
- **Exemplos**: Ver pasta `examples/`

---

**Desenvolvido com ❤️ usando KOA Framework**
