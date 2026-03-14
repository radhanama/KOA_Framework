# KOA Framework — Referência detalhada de Jobs

Este documento descreve, com foco **operacional** e **de integração**, cada job do `koa_framework` e como ele se conecta ao `Box` (estado compartilhado) e à pipeline concreta usada no QuemPUC.

O objetivo aqui é deixar claro, para cada job:

- **Entrada (conceitual)**: o que *representa* o que está entrando (ex.: artigos/records ainda não tratados).
- **Saída (conceitual)**: o que *representa* o que sai (ex.: arquivos Prolog por artigo, KB final).
- **Mapeamento técnico no Box**: onde isso fica no `Box`/`artifacts` (quando você precisar debugar/integrar).

> Arquivos-chave para navegar:
> - Pipeline concreta (QuemPUC): `app/instances/pipelines/koa_ontology_pipeline.py`
> - Jobs (KOA): `KOA/koa_framework/pipeline/jobs/*.py`
> - Conceitos (Jobs/Pipeline/Box): `KOA/koa_framework/JOBS_PIPELINE_BOX.md`

---

## Como ler este documento

### `Box`: atributos vs `box.artifacts`
O `Box` (`koa_framework/pipeline/box.py`) carrega:

- **Atributos “tipados”** (caminhos e runtime, ex.: `output_dir`, `ontology_bootstrap_file`, `competency_questions_file`).
- **`artifacts` (dict)** — armazenamento flexível para dados entre etapas.

### `validate()` e “skips”
A `Pipeline` (`koa_framework/pipeline/pipeline.py`) executa jobs em sequência, mas **pula** o job quando `validate()` retorna `False`, registrando o nome em `skipped_jobs`.

---

## Parte A — Jobs da `KoaOntologyPipeline` (pipeline principal do QuemPUC)

A `KoaOntologyPipeline` (QuemPUC) **compõe** jobs do KOA Framework e injeta comportamento de domínio via `DocumentSource` (por exemplo, buscar artigos no Neo4j/DB e montar prompts com contexto).

- Classe: `app/instances/pipelines/koa_ontology_pipeline.py::KoaOntologyPipeline`
- Ordem (por padrão):
  1. `OnboardingJob`
  2. `OntologyBootstrapJob`
  3. `BootstrapGuidedOnboardingJob`
  4. `GenericOntologyGroundingJob` (0..N, uma instância por ontologia configurada)
  5. `PrepareCompetencyQuestionsJob`
  6. `SemanticUnpackingJob`
  7. `SemanticBridgeJob`
  8. `ConcatenateArtifactsJob`
  9. `KoaMergeKBJob`

### A.0 — Mapa rápido (entrada/saída em termos conceituais)

| Etapa | Job | Entrada (conceitual) | Saída (conceitual) |
|---:|---|---|---|
| 1 | `OnboardingJob` | Artigos/records ainda não tratados (texto + metadados) | Modelos Prolog base (1 arquivo por artigo) |
| 2 | `OntologyBootstrapJob` | Pelo menos 1 modelo Prolog base válido | TBox “congelada” (schema) em Prolog para guiar consistência |
| 3 | `BootstrapGuidedOnboardingJob` | Artigos + TBox bootstrap | Modelos Prolog guiados (estrutura alinhada ao schema) |
| 4 | `GenericOntologyGroundingJob` | Modelos guiados + ontologia de referência (VIVO/CSO/UFO/…) | Modelos grounded (1 arquivo por artigo) + um consolidado por ontologia |
| 5 | `PrepareCompetencyQuestionsJob` | Artigos + perguntas de competência (requisitos de informação) | Documento textual de requisitos (perguntas + abstracts) |
| 6 | `SemanticUnpackingJob` | Documento textual de requisitos | Requisitos semânticos estruturados (JSON/YAML) + fatos Prolog de requisitos |
| 7 | `SemanticBridgeJob` | Requisitos (Prolog) + modelos (guiados/grounded) | Ponte semântica determinística (arquivos Prolog por modelo) |
| 8 | `ConcatenateArtifactsJob` | Arquivos Prolog por artigo (várias categorias) | Arquivos Prolog concatenados por categoria (para auditoria/merge) |
| 9 | `KoaMergeKBJob` | Lista de artefatos Prolog a combinar + header/config | Uma KB Prolog final única, sanitizada e pronta para consulta |

---

## A.1) `OnboardingJob` (Etapa 1)

- **Arquivo/classe**: `pipeline/jobs/onboarding_job.py::OnboardingJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/1_KOA_Onboarding.ipynb`

### Entrada (conceitual)
- Coleção de **artigos/records** (por exemplo vindos do banco/Neo4j) que ainda não foram convertidos em conhecimento formal.
- Cada item normalmente carrega um `uid` e algum texto (`content`, `abstract`, etc.), além de metadados úteis para o prompt.

### Saída (conceitual)
- Um conjunto de **modelos Prolog base**, tipicamente “um arquivo por artigo”.
- Um índice/relatório de execução (quais `uid`s geraram arquivo, quais falharam, tamanhos etc.).

### Mapeamento técnico no Box
- **Consome**: `records` (via `DocumentSource` ou `box.artifacts["records"]`) e `box.output_dir`
- **Produz**:
  - diretório `<output_dir>/onboarding/` com `KOA_<uid>.pl`
  - `box.artifacts["onboarding_models"]`, `onboarding_results`, `onboarding_completed`, `onboarding_dir`

### Como faz (mecânica)
- Orquestração via **composição** com `RecordProcessor` (resume por arquivo, pacing e retry/backoff).
- Chamada LLM em modo multi-part via `OntologyGenerationAgent.generate_from_content(...)`.

### Dependências principais
- `koa_framework/pipeline/document_source.py::DocumentSource`
- `koa_framework/pipeline/record_processor.py::RecordProcessor`
- `koa_framework/pipelines/gemini_onboarding.py::OntologyGenerationAgent`

---

## A.2) `OntologyBootstrapJob` (Etapa 2)

- **Arquivo/classe**: `pipeline/jobs/ontology_bootstrap_job.py::OntologyBootstrapJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/2_KOA_Ontology_Bootstrapping.ipynb`

### Entrada (conceitual)
- Pelo menos um **modelo Prolog base** válido (gerado na etapa 1).

### Saída (conceitual)
- Um arquivo Prolog que funciona como **TBox/bootstrap**: um schema congelado (assinaturas/estrutura) que padroniza a forma dos modelos nas próximas etapas.

### Mapeamento técnico no Box
- **Consome**: `box.artifacts["onboarding_models"]` e `box.output_dir`
- **Produz**:
  - `<output_dir>/KOA_ontology_bootstrap.pl`
  - `box.ontology_bootstrap_file`
  - `box.artifacts["bootstrap_completed"] = True` e `box.artifacts["gold_model"]`

### Como faz
- Sem LLM (puro Python)
- Usa `koa_framework/pipelines/tbox_bootstrap.py::generate_ontology_bootstrap(...)`

---

## A.3) `BootstrapGuidedOnboardingJob` (Etapa 3)

- **Arquivo/classe**: `pipeline/jobs/bootstrap_guided_onboarding_job.py::BootstrapGuidedOnboardingJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/3_KOA_Onboarding_from_Bootstrap.ipynb`

### Entrada (conceitual)
- Os mesmos **artigos/records** da etapa 1.
- A **TBox/bootstrap** produzida na etapa 2 (o schema congelado).

### Saída (conceitual)
- Um conjunto de **modelos Prolog guiados** (um arquivo por artigo), agora gerados “sob restrição” do schema, o que tende a reduzir variação estrutural e melhorar consistência.

### Mapeamento técnico no Box
- **Consome**: `bootstrap_completed`, `box.ontology_bootstrap_file`, `records`, `box.output_dir`
- **Produz**:
  - `<output_dir>/guided/KOA_<uid>_guided.pl`
  - `box.artifacts["guided_models"]`, `guided_results`, `guided_completed`, `guided_dir`

### Como faz
- Orquestração com `RecordProcessor`.
- Chamada LLM multi-part via `ModelGenerationAgent.generate_from_content(...)`.

---

## A.4) `GenericOntologyGroundingJob` (Etapa 4 — 0..N instâncias)

- **Arquivo/classe**: `pipeline/jobs/generic_ontology_grounding_job.py::GenericOntologyGroundingJob`
- **Equivalência (notebook)**: generalização do `KOA/new_notebooks/4_KOA_Onboarding_from_UFO.ipynb`

### Entrada (conceitual)
- Modelos Prolog guiados (etapa 3).
- Uma **ontologia de referência** (VIVO, CSO, UFO, etc.) que define classes/relacionamentos desejados.

### Saída (conceitual)
- Modelos Prolog “grounded”: os modelos guiados reescritos/ajustados para **alinhar vocabulário e estrutura** à ontologia alvo.
- Um arquivo consolidado por ontologia (útil para auditoria e para merge posterior).

### Mapeamento técnico no Box
- **Consome**: `guided_models`, `guided_completed`, `box.output_dir` e o parâmetro `ontology_source`
- **Produz** (para ontologia `VIVO`):
  - `<output_dir>/vivo_grounding/KOA_VIVO_<uid>.pl`
  - `<output_dir>/KOA_all_vivo_grounded.pl`
  - `box.artifacts["vivo_grounded_models"]`, `vivo_grounding_file`, `vivo_grounding_results`, `vivo_grounding_completed`

### Como faz (resumo)
- Analisa a ontologia (`OntologyAnalyzer`) e gera um prompt específico via LLM.
- Cacheia o prompt em SQLite para reaproveitar (reduz custo/latência).
- Aplica o prompt a cada modelo guided, com `resume` baseado em arquivo.

### Notas de integração (importante)
- A etapa 7 (`SemanticBridgeJob`) **não consome automaticamente** `vivo_grounded_models`/`cso_grounded_models`. Se você quer que ela use grounded, o runner deve escolher e expor isso como a lista “oficial” de modelos a usar (ex.: preencher `grounded_models`).
- O merge final (etapa 9) só inclui o que você apontar em `merge_artifact_files`.

---

## A.5) `PrepareCompetencyQuestionsJob` (Etapa 5)

- **Arquivo/classe**: `pipeline/jobs/prepare_questions_job.py::PrepareCompetencyQuestionsJob`

### Entrada (conceitual)
- Os **artigos/records** (para anexar contexto, principalmente abstracts).
- Um conjunto de **perguntas de competência** (as necessidades de informação que vão orientar a extração semântica).

### Saída (conceitual)
- Um único arquivo texto com:
  - cabeçalho com perguntas de competência
  - seção com abstracts/metadados dos artigos

### Mapeamento técnico no Box
- **Consome**: `box.artifacts["records"]` e overrides opcionais (`competency_questions`, `max_abstract_chars`, `competency_header_title`)
- **Produz**:
  - `<output_dir>/academic_requirements.txt`
  - `box.competency_questions_file`

---

## A.6) `SemanticUnpackingJob` (Etapa 6)

- **Arquivo/classe**: `pipeline/jobs/semantic_unpacking_job.py::SemanticUnpackingJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/5_KOA_Semantic_Unpacking.ipynb`

### Entrada (conceitual)
- O documento textual de requisitos (perguntas + abstracts) produzido na etapa 5.

### Saída (conceitual)
- Uma estrutura semântica canônica dos requisitos, exportada em:
  - JSON (extração)
  - YAML (representação rica)
  - Prolog (fatos de requisitos para grounding/bridge)

### Mapeamento técnico no Box
- **Consome**: `box.competency_questions_file`, `box.output_dir` e (opcional) `box.llm_model`
- **Produz**:
  - `koa_semantic_requirements_extracted.json/.yml/.pl` em `output_dir`
  - `box.semantic_requirements_file` (YAML)
  - `box.artifacts["semantic_requirements_prolog"]` + flags de conclusão

---

## A.7) `SemanticBridgeJob` (Etapa 7)

- **Arquivo/classe**: `pipeline/jobs/semantic_bridge_job.py::SemanticBridgeJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/6_KOA_Semantic_Ground_Bootstrapping.ipynb`

### Entrada (conceitual)
- Requisitos semânticos (idealmente em Prolog) vindos da etapa 6.
- Um conjunto de modelos Prolog (guiados ou grounded) contra os quais a ponte será construída.

### Saída (conceitual)
- Arquivos Prolog que implementam uma **ponte determinística** (lexical + utilidades) entre requisitos e modelos.
- Em modo legado, pode gerar uma ponte simples em TTL.

### Mapeamento técnico no Box
- **Consome**: `semantic_requirements_prolog` (preferencial) e a lista de modelos (prioridade: `grounded_models` → `ufo_models` → `guided_models`)
- **Produz**:
  - lista `semantic_bridge_files` (paths)
  - `box.semantic_bridge_file` (primeiro arquivo)

---

## A.8) `ConcatenateArtifactsJob` (Etapa 8)

- **Arquivo/classe**: `pipeline/jobs/concatenate_artifacts_job.py::ConcatenateArtifactsJob`

### Entrada (conceitual)
- Coleções de arquivos Prolog “por artigo” (onboarding, guided e ponte semântica), quando existirem.

### Saída (conceitual)
- Arquivos Prolog consolidados por categoria, úteis para:
  - auditoria (“o que entrou no merge?”)
  - depuração
  - reduzir a complexidade do merge final

### Mapeamento técnico no Box
- **Consome**: listas de paths em `onboarding_models`, `guided_models`, `semantic_bridge_files`
- **Produz** (arquivos em `output_dir`):
  - `KOA_all_onboarding_models.pl`, `KOA_all_guided_models.pl`, `KOA_semantic_ground_academic.pl`

---

## A.9) `KoaMergeKBJob` (Etapa 9)

- **Arquivo/classe**: `pipeline/jobs/merge_kb_job.py::KoaMergeKBJob`

### Entrada (conceitual)
- Um conjunto de artefatos Prolog (arquivos) que devem ser combinados na KB final.
- Um cabeçalho/configuração (comentários e flags Prolog) para a KB consolidada.

### Saída (conceitual)
- Uma KB Prolog única (arquivo final) pronta para carregar/consultar.
- Métricas de merge (linhas, tamanho etc.).

### Mapeamento técnico no Box
- **Consome**: `merge_artifact_files`, `merge_kb_filename`, `merge_kb_header_lines` (geralmente setados pela pipeline concreta)
- **Produz**:
  - KB final em `output_dir`
  - `box.artifacts["merge_result"]`

### Sanitização aplicada (importante em produção)
Antes de anexar cada artefato no arquivo final, o job remove diretivas perigosas, corrige IDs hex sem aspas e elimina vazamentos comuns de prompt, além de um reparo simples de parêntese faltando.

---

## Parte B — Jobs utilitários / pipelines auxiliares (fora da `KoaOntologyPipeline`)

Esses jobs são úteis em outros fluxos (consulta, pós-processamento, ingestão alternativa), mas **não** fazem parte da `KoaOntologyPipeline` por padrão.

### B.1) `QueryEngineJob`

- **Arquivo/classe**: `pipeline/jobs/query_engine_job.py::QueryEngineJob`

**Entrada (conceitual)**
- Um repositório/persistência de conhecimento já carregado (ontologias/artefatos).
- A ponte semântica gerada (para apoiar clarificação e consulta).

**Saída (conceitual)**
- Um motor de consulta híbrida pronto (consulta + clarificação), exposto para a camada de aplicação.

**Mapeamento técnico no Box**
- Consome `persister` e `box.semantic_bridge_file`
- Produz `hybrid_engine`, `clarification_engine`, `query_engine`

### B.2) `SemanticRefinementJob`

- **Arquivo/classe**: `pipeline/jobs/semantic_refinement_job.py::SemanticRefinementJob`

**Entrada (conceitual)**
- Ontologias base já persistidas.
- Um conjunto de regras semânticas (Prolog) para refinamento.

**Saída (conceitual)**
- Ontologias refinadas salvas de volta na persistência.

### B.3) `TextToPrologJob`

- **Arquivo/classe**: `pipeline/jobs/text_to_prolog_job.py::TextToPrologJob`

**Entrada (conceitual)**
- Documentos textuais genéricos (não necessariamente o formato do fluxo acadêmico).

**Saída (conceitual)**
- Um bloco de fatos Prolog com score de confiança + estatísticas de extração.

### B.4) `LoadPrologKBJob`

- **Arquivo/classe**: `pipeline/jobs/load_prolog_kb_job.py::LoadPrologKBJob`

**Entrada (conceitual)**
- Uma pasta contendo `.pl` (uma KB “em arquivos”).

**Saída (conceitual)**
- Um `PrologEngine` com os arquivos carregados, pronto para queries.

### B.5) `MergeDeduplicateJob`

- **Arquivo/classe**: `pipeline/jobs/merge_deduplicate_job.py::MergeDeduplicateJob`

**Entrada/Saída (conceitual)**
- Recebe várias listas (de itens com ID) e retorna uma lista única, deduplicada.

### B.6) `RecordProcessingJob` (job utilitário)

- **Arquivo/classe**: `pipeline/jobs/record_processing_job.py::RecordProcessingJob`

**Entrada/Saída (conceitual)**
- Mesmo padrão “lista de records → LLM → 1 arquivo por record”, com resume/progresso.

> Importante: a pipeline principal atual usa **`RecordProcessor` (helper por composição)** em vez de herdar `RecordProcessingJob`.

---

## Parte C — Utilitários importantes (não são jobs)

### C.1) `DocumentSource`
- Separa “buscar documentos + montar prompts + armazenar resultados” da lógica do job.

### C.2) `RecordProcessor`
- Padroniza confiabilidade (resume/retry/pacing/ETA) sem crescer a hierarquia de classes.

### C.3) Templates de prompt do grounding
- `GenericOntologyGroundingJob` depende de templates em `koa_framework/pipeline/prompts/templates/`.
- Em ambientes empacotados/containers, garanta que esses templates existam no runtime.

---

## Resumo executivo

- **Fluxo principal**: artigos (não tratados) → modelos Prolog (base/guiados/grounded) → requisitos semânticos → ponte → KB final.
- **O Box** mantém estado e caminhos; **os jobs** produzem artefatos; **a pipeline** decide a ordem e registra skips.
- Para “trocar” guided vs grounded no restante do fluxo, o ponto de integração é o runner (decidir qual coleção de modelos vira a fonte oficial para bridge/merge).
