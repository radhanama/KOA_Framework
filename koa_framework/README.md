# koa_framework

Framework experimental para o KnowOntoAsk (KOA), extraído dos notebooks deste repositório.

O objetivo é transformar o fluxo:

1. PDF / textos não estruturados → `.txt` (ingestion)
2. `.txt` → Ontologia Prolog (onboarding)
3. Ontologia Prolog → Ontologia enriquecida (competency questions)
4. Ontologia Prolog → Execução Prolog (pyswip) e/ou Q&A via LLM

em um conjunto de módulos reutilizáveis.

## Estrutura

- `ingestion/`
  - `pdf_extractor.py` – `PdfToTextExtractor`: converte PDFs em `.txt`.
- `onboarding/`
  - `ontology_generation.py` – `OntologyGenerationAgent`: gera Prolog a partir de texto.
  - `semantic_refinement.py` – `SemanticRefinementAgent`: refina ontologia Prolog.
- `competency/`
  - `questions.py` – `CompetencyQuestionsLoader`: lê perguntas de competência de um arquivo.
  - `enricher.py` – `CompetencyBasedEnricher`: enriquece a ontologia com base nas perguntas.
- `prolog/`
  - `repository.py` – `PrologRepository`: salva/carrega ontologias `.pl`.
  - `engine.py` – `PrologEngine`: executa Prolog via `pyswip`.
  - `llm_assistant.py` – `LLMPrologQueryAssistant`: LLM sobre o modelo Prolog.
- (futuro) `datasources/`, `query/`, `config/`, `api/`.

## Fluxo de uso básico

### 1. PDF → texto

```python
from koa_framework.ingestion.pdf_extractor import PdfToTextExtractor

files_config = {
    "048_2022 ETL.pdf": (5, None, 60),
}

extractor = PdfToTextExtractor(
    input_dir="/caminho/para/pdfs",
    output_dir="/caminho/para/txts",
    files_config=files_config,
)

txt_files = extractor.extract_all()
```

### 2. Texto → Prolog

```python
import os
from koa_framework.onboarding.ontology_generation import OntologyGenerationAgent

os.environ["GOOGLE_API_KEY"] = "SUA_CHAVE_AQUI"

agent = OntologyGenerationAgent()
prolog_code = agent.generate_from_file(txt_files[0])
```

### 3. Salvar ontologia

```python
from koa_framework.prolog.repository import PrologRepository

repo = PrologRepository(base_dir="/caminho/para/ontologias")
pl_path = repo.save("048_2022_ETL", prolog_code)
```

### 4. Enriquecer com perguntas de competência

```python
from koa_framework.competency.questions import CompetencyQuestionsLoader
from koa_framework.competency.enricher import CompetencyBasedEnricher

loader = CompetencyQuestionsLoader("/caminho/KOA_competency_questions.txt")
questions = loader.load()

enricher = CompetencyBasedEnricher()
prolog_enriched = enricher.enrich(prolog_code, questions)
```

### 5. Executar Prolog

```python
from koa_framework.prolog.engine import PrologEngine

engine = PrologEngine()
engine.load_from_string(prolog_enriched)

result = engine.query("contract_number(Number)")
print(result)
```

### 6. Fazer perguntas via LLM usando o modelo Prolog

```python
from koa_framework.prolog.llm_assistant import LLMPrologQueryAssistant

assistant = LLMPrologQueryAssistant()
answer = assistant.answer_question(prolog_enriched, "Qual é o número do contrato?")
print(answer)
```

## Notas

- Este framework depende de bibliotecas usadas nos notebooks (google-generativeai, langchain, pyswip, etc.).
- A configuração detalhada de ambiente e instalação de dependências ainda deve ser consolidada em um `requirements.txt` e/ou documentação adicional.
- Os exemplos assumem que você já tem os contratos e arquivos de perguntas no mesmo formato que os notebooks originais.
