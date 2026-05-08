# koa_framework

Framework experimental para o KnowOntoAsk (KOA), extraído dos notebooks deste repositório.

## Visão Geral

O objetivo é transformar o fluxo de conhecimento não estruturado em uma base consultável:

1. **PDF / textos não estruturados** → `.txt` (ingestion)
2. **`.txt`** → Ontologia Prolog (onboarding)
3. **Ontologia Prolog** → Ontologia enriquecida (competency questions)
4. **Ontologia Prolog** → Execução Prolog (pyswip) e/ou Q&A via LLM

## Instalação

```bash
# Instalar dependências
pip install -r requirements.txt

# Instalar SWI-Prolog (necessário para PrologEngine)
# Ubuntu/Debian:
sudo apt-get install swi-prolog

# macOS:
brew install swi-prolog
```

## Configuração

Defina sua chave de API do Google Gemini:

```bash
export GOOGLE_API_KEY='sua-chave-aqui'
```

## Estrutura do Framework

```
koa_framework/
├── config/             # Configurações centralizadas
│   ├── __init__.py
│   └── settings.py     # Settings, modelos padrão, variáveis de ambiente
├── ingestion/          # Extração de documentos
│   └── pdf_extractor.py    # PdfToTextExtractor: PDFs → TXT
├── onboarding/         # Geração de ontologia Prolog
│   ├── ontology_generation.py   # OntologyGenerationAgent: texto → Prolog
│   └── semantic_refinement.py   # SemanticRefinementAgent: refinamento
├── competency/         # Perguntas de competência
│   ├── questions.py    # CompetencyQuestionsLoader: carrega perguntas
│   └── enricher.py     # CompetencyBasedEnricher: enriquece ontologia
├── prolog/             # Motor Prolog
│   ├── repository.py   # PrologRepository: salva/carrega .pl
│   ├── engine.py       # PrologEngine: executa Prolog via pyswip
│   └── llm_assistant.py  # LLMPrologQueryAssistant: Q&A via LLM
└── query/              # Sistema de consulta híbrida
    ├── intent_refinement.py  # IntentRefinementLLM: unpacking de perguntas
    └── hybrid_engine.py      # HybridQueryEngine: execução híbrida
```

## Uso Básico

### 1. Extrair texto de PDFs

```python
from koa_framework import PdfToTextExtractor

files_config = {
    "048_2022 ETL.pdf": (5, None, 60),  # (linha_inicial, linha_final, num_páginas)
}

extractor = PdfToTextExtractor(
    input_dir="./pdfs",
    output_dir="./txts",
    files_config=files_config,
)

txt_files = extractor.extract_all()
```

### 2. Gerar ontologia Prolog

```python
from koa_framework import OntologyGenerationAgent
import os

os.environ["GOOGLE_API_KEY"] = "sua-chave-aqui"

agent = OntologyGenerationAgent()
prolog_code = agent.generate_from_file(txt_files[0])
# ou
prolog_code = agent.generate_from_text("Texto do contrato...")
```

### 3. Salvar ontologia

```python
from koa_framework import PrologRepository

repo = PrologRepository(base_dir="./ontologias")
pl_path = repo.save("contrato_048_2022", prolog_code)
```

### 4. Enriquecer com perguntas de competência

```python
from koa_framework import CompetencyQuestionsLoader, CompetencyBasedEnricher

# Carregar perguntas
loader = CompetencyQuestionsLoader("./competency_questions.txt")
questions = loader.load()

# Enriquecer ontologia
enricher = CompetencyBasedEnricher()
prolog_enriched = enricher.enrich(prolog_code, questions)
```

### 5. Executar consultas Prolog

```python
from koa_framework import PrologEngine

engine = PrologEngine()
engine.load_from_string(prolog_enriched)

# Consulta direta
results = engine.query("contract_number(Number)")
print(results)  # [{'Number': '048/2022'}]
```

### 6. Consultar via LLM

```python
from koa_framework import LLMPrologQueryAssistant

assistant = LLMPrologQueryAssistant()
answer = assistant.answer_question(
    prolog_enriched, 
    "Qual é o número do contrato?"
)
print(answer)
```

### 7. Fluxo completo com Intent Refinement

```python
from koa_framework import IntentRefinementLLM, HybridQueryEngine

# Refinar pergunta do usuário
intent_llm = IntentRefinementLLM()
intent = intent_llm.refine("Qual contrato tem serviços de ETL?")

# Executar consulta híbrida
hqe = HybridQueryEngine(engine)
result = hqe.run(intent)
print(result)
```

## Configurações Avançadas

### Usando configurações centralizadas

```python
from koa_framework import settings

# Modelos disponíveis
print(settings.DEFAULT_MODEL)  # "gemini-2.0-flash-lite"
print(settings.FLASH_MODEL)    # "gemini-2.0-flash"

# Validar API key
api_key = settings.validate_api_key()  # Lança ValueError se não configurada
```

### Customizar modelos LLM

```python
# Usar modelo mais poderoso
agent = OntologyGenerationAgent(model_name="gemini-2.0-flash")

# Usar chave de API alternativa
enricher = CompetencyBasedEnricher(api_key_env="MY_CUSTOM_API_KEY")
```

## Exemplos Completos

Veja os scripts de demonstração:
- `demo_pipeline.py` - Fluxo básico completo
- `demo_end_to_end.py` - Fluxo com intent refinement e consulta híbrida

## Referências

Este framework foi extraído e refatorado dos notebooks experimentais em:
- `notebooks/KOA_Onboarding_Gemini.ipynb`
- `poc/KOA_Onboarding_Gemini.ipynb`
- `testes/KOA_Query_Prolog.ipynb`
- `testes/KOA_LLM_Prolog.ipynb`

Para documentação completa, veja:
- `framework_documentation.md` - Visão conceitual
- `koa_framework_technical_spec.md` - Especificação técnica
- `koa_framework/JOBS_PIPELINE_BOX.md` - Arquitetura de execução (Jobs, Pipeline e Box)
- `koa_framework/JOBS_DETAILED_REFERENCE.md` - Referência detalhada de cada job

## Limitações e Próximos Passos

- [ ] Integração com datasources SQL (módulo `datasources/` planejado)
- [ ] API HTTP/REST (módulo `api/` planejado)
- [ ] Testes automatizados
- [ ] Suporte a múltiplos idiomas
- [ ] Cache de resultados LLM
- [ ] Métricas e observabilidade
