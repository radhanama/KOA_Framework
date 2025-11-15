# KnowOntoAsk (KOA) – Especificação Técnica do Framework

Este documento descreve a arquitetura técnica do framework KOA, a partir dos notebooks existentes em `notebooks/`, `poc/` e `testes/`. O objetivo é transformar os fluxos atuais (Onboarding, Unpacking, Ontologia Prolog, Query, Prolog Engine, etc.) em um **framework reutilizável**, com classes claras, responsabilidades bem definidas e pontos de extensão para novos domínios.

> Sempre que possível, indicamos em qual notebook a lógica original aparece, para facilitar a migração.

---

## 1. Visão geral da arquitetura

### 1.1. Fluxo conceitual KOA

1. **Ingestão de documentos**
   - De PDFs e outros formatos para texto limpo (ex.: contratos BNDES).
2. **Onboarding / Ontologia Prolog**
   - Geração da ontologia Prolog a partir de textos brutos via LLM.
3. **Enriquecimento semântico (Perguntas de Competência)**
   - Uso de perguntas de competência para criar novos fatos, regras e links em Prolog.
4. **Execução Prolog**
   - Carregamento e execução do modelo Prolog (via LLM ou via motor Prolog).
5. **Integração com dados estruturados** (futuro próximo)
   - Cruzamento do conhecimento simbólico (Prolog) com o banco corporativo.
6. **Query híbrida e UX**
   - LLM de refinamento de pergunta + motor híbrido (Prolog + DB) respondendo ao usuário.

### 1.2. Pacote Python proposto

Pacote sugerido: `koa_framework/`

- `ingestion/` – ETL de documentos (PDF → texto).
- `onboarding/` – geração e refinamento de ontologia Prolog a partir de texto.
- `competency/` – perguntas de competência e enriquecimento.
- `prolog/` – armazenamento e execução Prolog.
- `datasources/` – integração com fontes estruturadas (SQL, etc.).
- `query/` – refinamento de pergunta e execução híbrida.
- `config/` – configuração de API keys, paths, modelos LLM.
- `api/` – camadas de exposição (CLI, web, etc.).

---

## 2. Módulo `ingestion` – ETL de documentos

### 2.1. Classe `PdfToTextExtractor`

**Responsabilidade:** converter PDFs em arquivos `.txt` com conteúdo limpo, prontos para o onboarding.

**Inspirado em:** `poc/KnowOntoAsk_BNDES_ContratosTI_Gemini_v2.ipynb` (função `pdf_to_text`) e configuração de `files`.

```python
class PdfToTextExtractor:
    def __init__(self, input_dir: str, output_dir: str, files_config: dict):
        """files_config: {"arquivo.pdf": (indice_inicial, indice_final, num_pags)}"""

    def extract_all(self) -> list[str]:
        """Converte todos os PDFs configurados em .txt e retorna a lista de caminhos gerados."""
```

**Detalhes de implementação:**
- Usa `PyMuPDFLoader` (como no notebook) para ler cada PDF.
- Controla quais linhas de cada página usar (`indice_inicial`, `indice_final`).
- Grava um `.txt` por documento, com nome padronizado (ex.: `048_2022 ETL.txt`).

---

## 3. Módulo `onboarding` – Ontologia Prolog a partir de texto

### 3.1. Classe `OntologyGenerationAgent`

**Responsabilidade:** ler textos (contratos, documentos) e gerar um modelo Prolog base usando a LLM.

**Inspirado em:**
- `notebooks/KOA_Onboarding_Gemini.ipynb`
- `poc/KOA_Onboarding_Gemini.ipynb`

**Assinatura proposta:**

```python
class OntologyGenerationAgent:
    def __init__(self, model_name: str, api_key_env: str = "GOOGLE_API_KEY"):
        ...

    def generate_from_file(self, file_path: str) -> str:
        """Lê um arquivo .txt e devolve o código Prolog gerado como string."""

    def generate_from_text(self, text: str) -> str:
        """Recebe texto bruto e devolve o código Prolog correspondente."""
```

**Detalhes de prompt:**
- Baseado no prompt de `OntologyGenerationAgent` em `KOA_Onboarding_Gemini`, com exemplo de estrutura (`contrato`, partes, cláusulas, obrigações, regras de inferência).
- Output estritamente em Prolog (sem texto explicativo), como nos notebooks.

### 3.2. Classe `SemanticRefinementAgent`

**Responsabilidade:** refinar e enriquecer a ontologia Prolog base, usando a LLM.

**Inspirado em:**
- Classe `SemanticRefinementAgent` em `notebooks/KOA_Onboarding_Gemini.ipynb` e `poc/KOA_Onboarding_Gemini.ipynb`.

**Assinatura proposta:**

```python
class SemanticRefinementAgent:
    def __init__(self, model_name: str, api_key_env: str = "GOOGLE_API_KEY"):
        ...

    def refine(self, base_ontology: str, requirements: str | None = None) -> str:
        """Recebe ontologia Prolog base e retorna uma versão refinada (mais regras e fatos)."""
```

**Comportamento:**
- Pode receber texto com “requisitos semânticos” (ex.: áreas de foco: segurança, terceirização, SLA).
- Usa Gemini para gerar uma nova versão do código Prolog, mantendo a estrutura e adicionando fatos/regras.

---

## 4. Módulo `competency` – Perguntas de Competência

### 4.1. Classe `CompetencyQuestionsLoader`

**Responsabilidade:** carregar e gerenciar perguntas de competência a partir de arquivos `.txt`.

**Inspirado em:**
- Trecho que cria `KOA_competency_questions.txt` em `poc/KOA_Onboarding_Gemini.ipynb`.

```python
class CompetencyQuestionsLoader:
    def __init__(self, path: str):
        ...

    def load(self) -> list[str]:
        """Retorna a lista de perguntas de competência."""
```

### 4.2. Classe `CompetencyBasedEnricher`

**Responsabilidade:** dado um modelo Prolog e uma lista de perguntas de competência, usar a LLM para gerar novos fatos e regras.

```python
class CompetencyBasedEnricher:
    def __init__(self, model_name: str, api_key_env: str = "GOOGLE_API_KEY"):
        ...

    def enrich(self, base_ontology: str, questions: list[str]) -> str:
        """Retorna ontologia Prolog enriquecida com base nas perguntas de competência."""
```

**Fluxo típico:**
1. Carregar ontologia Prolog base (resultado do `OntologyGenerationAgent`).
2. Carregar perguntas de competência (`CompetencyQuestionsLoader`).
3. Rodar `enrich()` para obter ontologia enriquecida.

---

## 5. Módulo `prolog` – Armazenamento e Execução

### 5.1. Classe `PrologRepository`

**Responsabilidade:** gerenciar arquivos `.pl` (ontologias), associando-os a documentos e versões.

```python
class PrologRepository:
    def __init__(self, base_dir: str):
        ...

    def save(self, doc_id: str, ontology: str) -> str:
        """Salva a ontologia em um arquivo .pl e retorna o caminho."""

    def load(self, doc_id: str) -> str:
        """Carrega a ontologia .pl associada a um doc_id."""
```

### 5.2. Classe `PrologEngine` (modo pyswip)

**Responsabilidade:** carregar um modelo Prolog no motor SWI-Prolog (via `pyswip`) e executar queries.

**Inspirado em:**
- `testes/KOA_Query_Prolog.ipynb` (instalação de SWI + pyswip, extração de predicados e `prolog.assertz`).

```python
class PrologEngine:
    def __init__(self):
        ...  # inicializa pyswip.Prolog()

    def load_from_string(self, prolog_code: str) -> None:
        """Faz assertz de todos os predicados do código Prolog."""

    def query(self, query_str: str) -> list[dict]:
        """Executa a query Prolog e retorna os resultados em formato de lista de dicts."""
```

**Detalhes:**
- Reutiliza o regex usado em `KOA_Query_Prolog.ipynb` para separar fatos/regras.
- Trata erros de assertz e loga predicados problemáticos.

### 5.3. Classe `LLMPrologQueryAssistant`

**Responsabilidade:** usar a LLM para:
- responder perguntas diretamente a partir do modelo Prolog, ou
- gerar queries Prolog.

**Inspirado em:**
- `testes/KOA_LLM_Prolog.ipynb` (perguntas em linguagem natural usando `prolog_content`).
- `testes/KOA_LLM_Query_Prolog.ipynb` (gerar consultas Prolog).

```python
class LLMPrologQueryAssistant:
    def __init__(self, model_name: str, api_key_env: str = "GOOGLE_API_KEY"):
        ...

    def answer_question(self, prolog_model: str, question: str) -> str:
        """Responde em linguagem natural usando o modelo Prolog como contexto."""

    def suggest_prolog_query(self, prolog_model: str, question: str) -> str:
        """Gera uma consulta Prolog para responder à pergunta."""
```

---

## 6. Módulo `datasources` – Dados Estruturados

> Esta parte ainda não está completamente implementada nos notebooks, mas é fundamental na visão do framework que você descreveu.

### 6.1. Classe `SqlDataSource`

**Responsabilidade:** expor dados estruturados (banco corporativo) de forma coerente com o vocabulário Prolog.

```python
class SqlDataSource:
    def __init__(self, conn_string: str):
        ...

    def query(self, sql: str, params: dict | None = None) -> list[dict]:
        """Executa queries SQL básicas e retorna resultados em lista de dicts."""
```

### 6.2. Classe `SemanticMapper`

**Responsabilidade:** mapear entidades e relações Prolog para tabelas/colunas SQL.

```python
class SemanticMapper:
    def __init__(self, mapping_config: dict):
        ...  # mapping_config define como predicados Prolog se relacionam a tabelas/campos

    def map_prolog_to_sql(self, prolog_predicate: str) -> str:
        """Retorna um esqueleto de query SQL equivalente ao predicado Prolog."""
```

---

## 7. Módulo `query` – Refinamento de pergunta e Query Híbrida

### 7.1. Classe `IntentRefinementLLM`

**Responsabilidade:** atuar entre o usuário e o motor, refinando a pergunta em uma intenção estruturada.

```python
class IntentRefinementLLM:
    def __init__(self, model_name: str, api_key_env: str = "GOOGLE_API_KEY"):
        ...

    def refine(self, user_question: str) -> dict:
        """Retorna uma representação estruturada da intenção (alvo, filtros, tipo de resposta)."""
```

### 7.2. Classe `HybridQueryEngine`

**Responsabilidade:** orquestrar consultas simultâneas em Prolog e em dados estruturados, a partir de uma intenção.

```python
class HybridQueryEngine:
    def __init__(self, prolog_engine: PrologEngine, sql_source: SqlDataSource | None = None, mapper: SemanticMapper | None = None):
        ...

    def run(self, intent: dict) -> dict:
        """Executa a query híbrida (Prolog + SQL) e devolve um resultado agregado."""
```

**Fluxo típico:**
1. `IntentRefinementLLM.refine(question)` gera um `intent` (ex.: alvo: contrato, filtro: número, tipo: valor monetário).
2. `HybridQueryEngine.run(intent)` monta:
   - uma consulta Prolog relevante (usando predicados da ontologia),
   - uma consulta SQL (usando o `SemanticMapper`),
   - executa e combina resultados.

---

## 8. Módulo `config` – Configuração

### 8.1. Classe/arquivo `settings`

- Centraliza:
  - caminhos (`directory`, `persist_directory`),
  - nomes de modelos LLM (`gemini-2.0-flash`, `gemini-2.0-flash-lite`),
  - nomes/env vars de chaves (`GOOGLE_API_KEY`, etc.).

**Inspirado em:**
- Uso direto de `os.environ["GOOGLE_API_KEY"]` em vários notebooks.

---

## 9. Módulo `api` – Interfaces externas

> Pode ser implementado depois, mas a especificação já prevê:

- **CLI**: comandos como `koa-onboard`, `koa-query` para rodar pipelines de notebook via framework.
- **API HTTP**: endpoints para enviar documentos, perguntar ao sistema, etc.
- **Streamlit / UI**: experimento semelhante ao que aparece em `KnowOntoAsk_CapitalCity.ipynb`.

---

## 10. Mapeamento notebooks → módulos

- `poc/KnowOntoAsk_BNDES_ContratosTI_Gemini_v2.ipynb`
  - → `ingestion.PdfToTextExtractor`
- `notebooks/KOA_Onboarding_Gemini.ipynb` e `poc/KOA_Onboarding_Gemini.ipynb`
  - → `onboarding.OntologyGenerationAgent`
  - → `onboarding.SemanticRefinementAgent`
- `poc/KOA_Onboarding_Gemini.ipynb` (parte de perguntas de competência)
  - → `competency.CompetencyQuestionsLoader`
  - → `competency.CompetencyBasedEnricher`
- `testes/KOA_LLM_Prolog.ipynb` e `testes/KOA_LLM_Query_Prolog.ipynb`
  - → `prolog.LLMPrologQueryAssistant`
- `testes/KOA_Query_Prolog.ipynb`
  - → `prolog.PrologEngine`
- `poc/KnowOntoAsk_CapitalCity.ipynb`
  - → exemplo de uso com ontologia OWL (pode inspirar um futuro módulo `owl_support`).

---

## 11. Próximos passos de implementação

1. Criar o pacote `koa_framework/` com a estrutura de diretórios proposta.
2. Extrair as classes dos notebooks para arquivos `.py` usando esta especificação.
3. Criar testes mínimos para as classes principais (`OntologyGenerationAgent`, `PrologEngine`, `PdfToTextExtractor`).
4. Atualizar os notebooks para usar o framework ao invés de manter o código duplicado.

Este documento deve servir como guia central para a migração dos notebooks para um framework robusto e reutilizável, mantendo a lógica e aprendizados já presentes nos experimentos atuais.