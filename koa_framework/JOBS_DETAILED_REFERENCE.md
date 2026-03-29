# KOA Framework — Referência detalhada de Jobs

Este documento descreve, com foco **operacional** e **de integração**, cada job do `koa_framework` e como ele se conecta ao `Box` (estado compartilhado) e à pipeline concreta usada em uma instância.

Para cada job, você vai encontrar:

- **Entrada (conceitual)**: o que representa o que entra (ex.: artigos/records ainda não tratados).
- **Saída (conceitual)**: o que representa o que sai (ex.: Prolog por artigo, KB final).
- **Especificação do job**: **para quê existe**, **o que faz** e **como faz**.
- **Mapeamento técnico no Box**: onde isso aparece no `Box`/`artifacts` (para debug/integração).

> Arquivos-chave para navegar:
> - Pipeline concreta (exemplo de instância): `app/instances/pipelines/koa_ontology_pipeline.py`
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

## Parte A — Jobs da `KoaOntologyPipeline` (pipeline principal de exemplo)

A `KoaOntologyPipeline` (exemplo de instância) **compõe** jobs do KOA Framework e injeta comportamento de domínio via `DocumentSource` (por exemplo: buscar artigos no Neo4j/DB e montar prompts com contexto).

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
| 4 | `GenericOntologyGroundingJob` | Modelos guiados + ontologia de referência (VIVO/CSO/UFO/…) | Modelos grounded (1 arquivo por artigo) + consolidado por ontologia |
| 5 | `PrepareCompetencyQuestionsJob` | Artigos + perguntas de competência (requisitos de informação) | Documento textual de requisitos (perguntas + abstracts) |
| 6 | `SemanticUnpackingJob` | Documento textual de requisitos | Requisitos semânticos (JSON/YAML) + fatos Prolog de requisitos |
| 7 | `SemanticBridgeJob` | Requisitos (Prolog) + modelos (guiados/grounded) | Ponte semântica determinística (Prolog por modelo) |
| 8 | `ConcatenateArtifactsJob` | Prolog por artigo (várias categorias) | Prolog concatenado por categoria (para auditoria/merge) |
| 9 | `KoaMergeKBJob` | Artefatos Prolog a combinar + header/config | KB Prolog final única, sanitizada e pronta para consulta |

---

## A.1) `OnboardingJob` (Etapa 1)

- **Arquivo/classe**: `pipeline/jobs/onboarding_job.py::OnboardingJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/1_KOA_Onboarding.ipynb`

### Entrada (conceitual)
- Coleção de **artigos/records** (por exemplo vindos do banco/Neo4j) que ainda não foram convertidos em conhecimento formal.

### Saída (conceitual)
- Um conjunto de **modelos Prolog base**, tipicamente “um arquivo por artigo”.
- Um relatório de execução (quais itens foram processados, erros, tamanhos etc.).

### Especificação do job
- **Para quê existe**: criar a primeira representação formal (Prolog) a partir de texto, para que o resto da pipeline opere em cima de artefatos versionáveis/auditáveis.
- **O que faz**:
  1. obtém documentos/records (via `DocumentSource` ou do `Box`),
  2. para cada `uid`, monta um prompt e chama o LLM,
  3. grava 1 arquivo Prolog por record.
- **Como faz**:
  - usa `RecordProcessor` por **composição** para lidar com execução longa (resume por arquivo, pacing e logs),
  - chama o LLM em modo multi-part via `OntologyGenerationAgent.generate_from_content(...)`.

### Mapeamento técnico no Box
- **Consome**: `records` (via `DocumentSource` ou `box.artifacts["records"]`) e `box.output_dir`
- **Produz**:
  - diretório `<output_dir>/onboarding/` com `KOA_<uid>.pl`
  - `box.artifacts["onboarding_models"]`, `onboarding_results`, `onboarding_completed`, `onboarding_dir`

### Critérios de sucesso (operacional)
- Existem arquivos `.pl` não-vazios para uma parcela relevante dos `uid`s.
- O job registra erros por record sem derrubar a execução inteira.

---

## A.2) `OntologyBootstrapJob` (Etapa 2)

- **Arquivo/classe**: `pipeline/jobs/ontology_bootstrap_job.py::OntologyBootstrapJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/2_KOA_Ontology_Bootstrapping.ipynb`

### Entrada (conceitual)
- Pelo menos um **modelo Prolog base** válido (gerado na etapa 1).

### Saída (conceitual)
- Uma **TBox/bootstrap** em Prolog: schema congelado que padroniza a estrutura que os modelos devem seguir.

### Especificação do job
- **Para quê existe**: reduzir variação estrutural entre modelos e estabilizar a forma da KB antes do “guided onboarding”.
- **O que faz**:
  1. escolhe um “gold model” (primeiro arquivo Prolog existente da etapa 1),
  2. extrai um schema (TBox) a partir dele,
  3. grava o bootstrap em arquivo.
- **Como faz**: execução 100% Python, via `generate_ontology_bootstrap(...)`.

### Mapeamento técnico no Box
- **Consome**: `box.artifacts["onboarding_models"]` e `box.output_dir`
- **Produz**:
  - `<output_dir>/KOA_ontology_bootstrap.pl`
  - `box.ontology_bootstrap_file`
  - `box.artifacts["bootstrap_completed"] = True` e `box.artifacts["gold_model"]`

### Critérios de sucesso
- O arquivo bootstrap existe e não está vazio.
- `bootstrap_completed` está marcado, permitindo a etapa 3 validar.

---

## A.3) `BootstrapGuidedOnboardingJob` (Etapa 3)

- **Arquivo/classe**: `pipeline/jobs/bootstrap_guided_onboarding_job.py::BootstrapGuidedOnboardingJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/3_KOA_Onboarding_from_Bootstrap.ipynb`

### Entrada (conceitual)
- Artigos/records da etapa 1.
- A TBox/bootstrap da etapa 2 (schema congelado).

### Saída (conceitual)
- Modelos Prolog **guiados pelo schema** (um arquivo por artigo), com estrutura mais consistente.

### Especificação do job
- **Para quê existe**: reescrever/normalizar modelos a partir de uma TBox, tornando o conjunto mais homogêneo para grounding, bridge e merge.
- **O que faz**:
  1. valida que o bootstrap existe,
  2. para cada record, chama LLM com a TBox como guia,
  3. grava 1 arquivo `_guided.pl` por record.
- **Como faz**:
  - orquestra via `RecordProcessor` (resume/pacing/retry),
  - geração multi-part via `ModelGenerationAgent.generate_from_content(...)`.

### Mapeamento técnico no Box
- **Consome**: `bootstrap_completed`, `box.ontology_bootstrap_file`, `records`, `box.output_dir`
- **Produz**:
  - `<output_dir>/guided/KOA_<uid>_guided.pl`
  - `box.artifacts["guided_models"]`, `guided_results`, `guided_completed`, `guided_dir`

### Critérios de sucesso
- Existe um conjunto razoável de arquivos `_guided.pl`.
- `guided_completed` está marcado para liberar etapas posteriores.

---

## A.4) `GenericOntologyGroundingJob` (Etapa 4 — 0..N instâncias)

- **Arquivo/classe**: `pipeline/jobs/generic_ontology_grounding_job.py::GenericOntologyGroundingJob`
- **Equivalência (notebook)**: generalização do `KOA/new_notebooks/4_KOA_Onboarding_from_UFO.ipynb`

### Entrada (conceitual)
- Modelos Prolog guiados (etapa 3).
- Uma **ontologia de referência** (VIVO, CSO, UFO etc.) que define vocabulário/estrutura alvo.

### Saída (conceitual)
- Modelos Prolog **grounded**: versões alinhadas à ontologia alvo.
- Um consolidado por ontologia (útil para auditoria e potencialmente para o merge final).

### Especificação do job
- **Para quê existe**: alinhar semanticamente os modelos a ontologias externas (vocabulário padronizado), reduzindo ambiguidade e facilitando interoperabilidade.
- **O que faz**:
  1. obtém (ou gera) um prompt de grounding específico para a ontologia,
  2. aplica esse prompt a cada modelo guided,
  3. grava 1 arquivo grounded por `uid` + um arquivo merged da ontologia.
- **Como faz**:
  - analisa a ontologia com `OntologyAnalyzer`,
  - gera o prompt via LLM com template `ontology_prompt_generator`,
  - cacheia o prompt (`SqlitePromptCache`) para reaproveitar,
  - executa grounding por modelo com retry/backoff e `resume` por arquivo.

### Mapeamento técnico no Box
- **Consome**: `guided_models`, `guided_completed`, `box.output_dir` e o parâmetro `ontology_source`
- **Produz** (para ontologia `VIVO`):
  - `<output_dir>/vivo_grounding/KOA_VIVO_<uid>.pl`
  - `<output_dir>/KOA_all_vivo_grounded.pl`
  - `box.artifacts["vivo_grounded_models"]`, `vivo_grounding_file`, `vivo_grounding_results`, `vivo_grounding_completed`

### Notas de integração (importante)
- A etapa 7 (`SemanticBridgeJob`) **não consome automaticamente** `vivo_grounded_models`/`cso_grounded_models`.
  - Se você quer bridge/merge usando grounded, o runner deve escolher e expor isso (por exemplo, preencher `grounded_models` e ajustar `merge_artifact_files`).

### Critérios de sucesso
- Para a ontologia, o merged `KOA_all_<onto>_grounded.pl` existe e os grounded por `uid` foram gerados.

---

## A.5) `PrepareCompetencyQuestionsJob` (Etapa 5)

- **Arquivo/classe**: `pipeline/jobs/prepare_questions_job.py::PrepareCompetencyQuestionsJob`

### Entrada (conceitual)
- Artigos/records (principalmente abstracts/metadados).
- Perguntas de competência (necessidades de informação) que irão orientar extração semântica.

### Saída (conceitual)
- Um documento textual único com:
  - perguntas de competência (cabeçalho)
  - abstracts/metadados (corpo)

### Especificação do job
- **Para quê existe**: tornar o input do semantic unpacking reprodutível e auditável (um `.txt` por execução).
- **O que faz**: renderiza o cabeçalho com perguntas e concatena abstracts por record, respeitando limites de tamanho.
- **Como faz**: escreve `academic_requirements.txt` no `output_dir` usando defaults ou overrides do `Box`.

### Mapeamento técnico no Box
- **Consome**: `records` e overrides opcionais (`competency_questions`, `max_abstract_chars`, `competency_header_title`)
- **Produz**:
  - `<output_dir>/academic_requirements.txt`
  - `box.competency_questions_file`

### Critérios de sucesso
- O arquivo existe e contém perguntas + seção de abstracts.

---

## A.6) `SemanticUnpackingJob` (Etapa 6)

- **Arquivo/classe**: `pipeline/jobs/semantic_unpacking_job.py::SemanticUnpackingJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/5_KOA_Semantic_Unpacking.ipynb`

### Entrada (conceitual)
- Documento textual de requisitos (perguntas + abstracts) produzido na etapa 5.

### Saída (conceitual)
- Requisitos semânticos estruturados em:
  - JSON (extração)
  - YAML (representação rica)
  - Prolog (fatos para grounding/bridge)

### Especificação do job
- **Para quê existe**: transformar intenção/perguntas em uma estrutura canônica que possa ser validada, versionada e usada por bridging/clarificação.
- **O que faz**:
  1. lê o `.txt` de requisitos,
  2. chama a pipeline de extração semântica,
  3. exporta JSON/YAML/Prolog e registra caminhos.
- **Como faz**: delega para `run_semantic_unpacking(...)`, usando `box.llm_model` quando disponível (ou fallback legado Gemini).

### Mapeamento técnico no Box
- **Consome**: `box.competency_questions_file`, `box.output_dir` e (opcional) `box.llm_model`
- **Produz**:
  - `koa_semantic_requirements_extracted.json/.yml/.pl` em `output_dir`
  - `box.semantic_requirements_file` (YAML)
  - `box.artifacts["semantic_requirements_prolog"]` + flag `semantic_unpacking_completed`

### Critérios de sucesso
- Os 3 arquivos existem e não estão vazios; a flag `semantic_unpacking_completed` está marcada.

---

## A.7) `SemanticBridgeJob` (Etapa 7)

- **Arquivo/classe**: `pipeline/jobs/semantic_bridge_job.py::SemanticBridgeJob`
- **Equivalência (notebook)**: `KOA/new_notebooks/6_KOA_Semantic_Ground_Bootstrapping.ipynb`

### Entrada (conceitual)
- Requisitos semânticos (preferencialmente em Prolog) produzidos na etapa 6.
- Modelos Prolog (guiados ou grounded) contra os quais a ponte será construída.

### Saída (conceitual)
- Arquivos Prolog que implementam uma **ponte determinística** entre requisitos e modelos.
- (Fallback legado) uma ponte simples em TTL.

### Especificação do job
- **Para quê existe**: reduzir o “gap” entre linguagem dos requisitos e linguagem da KB, criando um artefato explícito que ajuda grounding/consulta.
- **O que faz**:
  1. escolhe a lista de modelos (grounded/guided),
  2. gera regras/fatos de ponte por modelo,
  3. registra os arquivos gerados.
- **Como faz**: delega para `run_semantic_ground(...)` (modo determinístico); se não houver `.pl` de requisitos, cai no fallback TTL.

### Mapeamento técnico no Box
- **Consome**: `semantic_requirements_prolog` (preferencial) e modelos em prioridade `grounded_models` → `ufo_models` → `guided_models`
- **Produz**:
  - lista `semantic_bridge_files` (paths)
  - `box.semantic_bridge_file` (primeiro arquivo)

### Critérios de sucesso
- Há ao menos 1 arquivo `KOA_semantic_ground_<id>.pl` e `semantic_bridge_completed` está marcado.

---

## A.8) `ConcatenateArtifactsJob` (Etapa 8)

- **Arquivo/classe**: `pipeline/jobs/concatenate_artifacts_job.py::ConcatenateArtifactsJob`

### Entrada (conceitual)
- Coleções de arquivos Prolog “por artigo” (onboarding, guided, bridge), quando existirem.

### Saída (conceitual)
- Arquivos consolidados por categoria, que tornam o merge final mais simples e auditável.

### Especificação do job
- **Para quê existe**: transformar “N arquivos por record” em poucos arquivos consolidados (melhor para auditoria e para o merge final).
- **O que faz**: concatena (quando existirem) onboarding models, guided models e bridge files.
- **Como faz**: escreve arquivos no `output_dir` com separadores (`% ── arquivo ──`) e ignora paths ausentes.

### Mapeamento técnico no Box
- **Consome**: listas de paths em `onboarding_models`, `guided_models`, `semantic_bridge_files`
- **Produz** (arquivos em `output_dir`):
  - `KOA_all_onboarding_models.pl`, `KOA_all_guided_models.pl`, `KOA_semantic_ground_academic.pl`

### Critérios de sucesso
- Os arquivos consolidados existem quando as listas de entrada não são vazias.

---

## A.9) `KoaMergeKBJob` (Etapa 9)

- **Arquivo/classe**: `pipeline/jobs/merge_kb_job.py::KoaMergeKBJob`

### Entrada (conceitual)
- Um conjunto de artefatos Prolog (arquivos) que devem compor a KB final.
- Header/configuração (comentários/flags) do arquivo final.

### Saída (conceitual)
- Uma KB Prolog única, sanitizada e pronta para carregar/consultar.
- Métricas de merge (linhas, tamanho etc.).

### Especificação do job
- **Para quê existe**: produzir um único artefato final carregável e estável, mitigando problemas típicos de saída de LLM (ruído, diretivas, IDs quebrados).
- **O que faz**:
  1. resolve a lista de arquivos que devem entrar no merge,
  2. aplica sanitização estrutural por arquivo,
  3. escreve um `.pl` final com seções e métricas.
- **Como faz**: concatena seções e aplica sanitização (remove `module/consult`, corrige hex IDs sem aspas, remove vazamentos comuns de prompt e repara um caso simples de parêntese faltando).

### Mapeamento técnico no Box
- **Consome**: `merge_artifact_files`, `merge_kb_filename`, `merge_kb_header_lines` (geralmente setados pela pipeline concreta)
- **Produz**:
  - KB final em `output_dir`
  - `box.artifacts["merge_result"]`

### Critérios de sucesso
- A KB final existe, tem tamanho > 0, e é carregável pelo engine Prolog (quando aplicável).

---

## Parte B — Jobs utilitários / pipelines auxiliares (fora da `KoaOntologyPipeline`)

Esses jobs são úteis em outros fluxos (consulta, pós-processamento, ingestão alternativa), mas **não** fazem parte da `KoaOntologyPipeline` por padrão.

### B.1) `QueryEngineJob`

- **Arquivo/classe**: `pipeline/jobs/query_engine_job.py::QueryEngineJob`

#### Entrada (conceitual)
- Um repositório/persistência de conhecimento já carregado (ontologias/artefatos).
- A ponte semântica gerada (para apoiar clarificação e consulta).

#### Saída (conceitual)
- Um motor de consulta híbrida pronto (consulta + clarificação), exposto para a camada de aplicação.

#### Especificação do job
- **Para quê existe**: encapsular a inicialização do stack de consulta (híbrido + clarificação) como uma etapa reutilizável.
- **O que faz**: cria `HybridEngine`, `ClarificationEngine` e compõe `ConversationalQueryEngine`.
- **Como faz**: carrega conhecimento do `persister`, carrega a ponte semântica e instancia os engines com configurações do `Box`.

#### Mapeamento técnico no Box
- Consome `persister` e `box.semantic_bridge_file`
- Produz `hybrid_engine`, `clarification_engine`, `query_engine`

---

### B.2) `SemanticRefinementJob`

- **Arquivo/classe**: `pipeline/jobs/semantic_refinement_job.py::SemanticRefinementJob`

#### Entrada (conceitual)
- Ontologias base já persistidas.
- Regras semânticas (Prolog) para refinamento.

#### Saída (conceitual)
- Ontologias refinadas salvas de volta na persistência.

#### Especificação do job
- **Para quê existe**: aplicar refinamentos pós-onboarding como passo controlado/versão-do-fluxo.
- **O que faz**: lê regras e aplica refinamento documento a documento.
- **Como faz**: usa `SemanticRefinementAgent` e grava resultados via `Persister` com sufixo `_refined`.

---

### B.3) `TextToPrologJob`

- **Arquivo/classe**: `pipeline/jobs/text_to_prolog_job.py::TextToPrologJob`

#### Entrada (conceitual)
- Documentos textuais genéricos (não necessariamente o formato do fluxo acadêmico).

#### Saída (conceitual)
- Um bloco de fatos Prolog com score de confiança + estatísticas de extração.

#### Especificação do job
- **Para quê existe**: fornecer um utilitário de extração texto→Prolog fora do fluxo KOA “acadêmico”.
- **O que faz**: monta prompt, chama provider, parseia fatos e filtra por confiança.
- **Como faz**: usa `llm_provider.generate(prompt)` e um parser simples linha-a-linha.

---

### B.4) `LoadPrologKBJob`

- **Arquivo/classe**: `pipeline/jobs/load_prolog_kb_job.py::LoadPrologKBJob`

#### Entrada (conceitual)
- Uma pasta contendo `.pl` (uma KB “em arquivos”).

#### Saída (conceitual)
- Um `PrologEngine` com os arquivos carregados, pronto para queries.

#### Especificação do job
- **Para quê existe**: padronizar o carregamento de KBs em disco, preservando ordem de arquivos “core”.
- **O que faz**: descobre `.pl`, carrega core files primeiro e depois o restante.
- **Como faz**: lê arquivos, chama `PrologEngine.load_from_string(..., use_temp_file=True)` e ignora os que falharem.

---

### B.5) `MergeDeduplicateJob`

- **Arquivo/classe**: `pipeline/jobs/merge_deduplicate_job.py::MergeDeduplicateJob`

#### Entrada/Saída (conceitual)
- Recebe várias listas (de itens com ID) e retorna uma lista única, deduplicada.

#### Especificação do job
- **Para quê existe**: consolidar resultados de múltiplas etapas (ou múltiplas fontes) com regra clara de prioridade.
- **O que faz**: merge em ordem, dedup por `id_field`, ordenação opcional.
- **Como faz**: mantém um set de IDs vistos e preserva o primeiro item encontrado.

---

### B.6) `RecordProcessingJob` (job utilitário)

- **Arquivo/classe**: `pipeline/jobs/record_processing_job.py::RecordProcessingJob`

#### Entrada/Saída (conceitual)
- Mesmo padrão “lista de records → LLM → 1 arquivo por record”, com resume/progresso.

#### Especificação do job
- **Para quê existe**: oferecer um *base job* quando você quer herdar (em vez de compor) a lógica de record processing.
- **O que faz**: implementa validação, processamento em lote, resume e armazenamento de resultados.
- **Como faz**: chama `call_llm_with_retry`, grava arquivos e mantém estatísticas/ETA.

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
