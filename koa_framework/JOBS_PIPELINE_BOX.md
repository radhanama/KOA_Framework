# KOA Framework: Jobs, Pipeline e Box

Este documento explica o núcleo de execução do framework KOA usando a analogia dos notebooks:

- **Cada `Job` funciona como um notebook/etapa isolada**.
- **A `Pipeline` é quem orquestra a ordem de execução desses jobs**.
- **O `Box` é a “memória compartilhada” entre todas as etapas**.

## 1) Como pensar a arquitetura

### Job = um notebook com responsabilidade única

No notebook antigo, cada bloco fazia uma parte do processo (onboarding, bootstrap, grounding, merge etc.).  
No framework, cada uma dessas partes virou uma classe `Job` com duas funções:

- `validate(box)`: decide se pode executar.
- `execute(box)`: executa a etapa e atualiza o `Box`.

### Box = estado único da execução

`Box` (em `koa_framework/pipeline/box.py`) carrega:

- caminhos e arquivos (`output_dir`, `competency_questions_file`, etc.),
- runtime (`llm_model`, `llm_model_name`, `language`, `domain`),
- e principalmente `artifacts` (dict com tudo que os jobs produzem e consomem).

Na prática: um job escreve em `box.artifacts` e o próximo job lê dali.

### Pipeline = orquestrador

`Pipeline` (em `koa_framework/pipeline/pipeline.py`) roda os jobs em sequência:

1. chama `validate()` de cada job,
2. executa apenas os válidos,
3. registra os jobs pulados em `box.artifacts["skipped_jobs"]`.

Ou seja, ela substitui o “rodar célula por célula” do notebook por uma execução padronizada e rastreável.

## 2) Mapeamento: jobs da pipeline KOA (equivalentes aos notebooks)

Os slides do `KnowOntoAsk.pptx` ajudam a entender *por que* cada etapa existe:

- Slides 3–5: problema de desalinhamento semântico e intenção vaga.
- Slides 7–8: hipótese de alinhamento + ciclo iterativo de clarificação.
- Slide 9: avaliação guiada por perguntas de competência.
- Slides 11–12: desenho conceitual da pipeline e ciclo epistêmico.
- Slides 13–17: resultado prático de clarificação progressiva para chegar a respostas úteis.

A pipeline principal usada no projeto (`KoaOntologyPipeline`) roda, em ordem:

1. **`OnboardingJob`**  
   Equivalente ao notebook de onboarding inicial.  
   Parte executada: texto/documento → modelo Prolog base por registro (`onboarding/*.pl`).  
   **Por que existe:** é o “semantic onboarding” do slide 10 (contribuição metodológica), transformando informação textual em conhecimento formal inicial.

2. **`OntologyBootstrapJob`**  
   Equivalente ao notebook de ontology bootstrapping.  
   Parte executada: extrai TBox congelada (schema) do modelo “gold”.  
   **Por que existe:** reduz variação estrutural entre modelos e melhora consistência semântica entre representações (slides 4 e 6).

3. **`BootstrapGuidedOnboardingJob`**  
   Equivalente ao guided onboarding.  
   Parte executada: regenera modelos usando a TBox como guia (`guided/*_guided.pl`).  
   **Por que existe:** força alinhamento com o schema comum, fechando lacunas entre modelos “soltos” e conhecimento comparável.

4. **`GenericOntologyGroundingJob`** (0..N instâncias, uma por ontologia)  
   Equivalente à etapa de grounding ontológico (VIVO/CSO/etc.).  
   Parte executada: gera/aproveita prompt de grounding e aplica nos modelos guided.  
   **Por que existe:** implementa diretamente a hipótese central dos slides 7–8: alinhar intenção e conhecimento por meio de grounding semântico explícito.

5. **`PrepareCompetencyQuestionsJob`**  
   Equivalente à preparação do texto de necessidades/perguntas de competência.  
   Parte executada: monta arquivo texto com perguntas + abstracts.  
   **Por que existe:** materializa o framework de avaliação por perguntas de competência (slide 9), que orienta extração e validação do conhecimento.

6. **`SemanticUnpackingJob`**  
   Equivalente ao notebook de semantic unpacking.  
   Parte executada: texto livre → JSON + YAML + Prolog de requisitos semânticos.  
   **Por que existe:** converte intenção vaga em estrutura formal negociável (slides 3, 7 e 8), preparando o ciclo de clarificação.

7. **`SemanticBridgeJob`**  
   Equivalente ao semantic ground bootstrapping.  
   Parte executada: cria ponte léxica determinística entre requisitos e modelos de conhecimento.  
   **Por que existe:** reduz o “gap semântico” entre linguagem da pergunta e linguagem da KB (slides 5 e 12).

8. **`ConcatenateArtifactsJob`**  
   Equivalente à etapa de consolidação intermediária.  
   Parte executada: concatena arquivos por tipo (`KOA_all_onboarding_models.pl`, `KOA_all_guided_models.pl`, etc.).  
   **Por que existe:** prepara rastreabilidade e insumos estáveis para merge/auditoria em pipelines longas.

9. **`KoaMergeKBJob`**  
   Equivalente ao merge final da KB.  
   Parte executada: junta artefatos Prolog em uma KB única, com sanitização estrutural.  
   **Por que existe:** entrega a base final consultável para decisão, fechando o ciclo “onboarding → grounding → exploração orientada a perguntas” (slides 10–12).

## 3) Outros jobs disponíveis no framework

Além da pipeline principal, o framework possui jobs reutilizáveis para outros fluxos:

- **`TextToPrologJob`**: extração estruturada de fatos Prolog a partir de texto.
- **`SemanticRefinementJob`**: refinamento semântico de ontologias base.
- **`LoadPrologKBJob`**: carga de múltiplos `.pl` em `PrologEngine`.
- **`MergeDeduplicateJob`**: merge e deduplicação de listas em `artifacts`.
- **`QueryEngineJob`**: inicializa motor híbrido conversacional (query + clarificação).
- **`RecordProcessingJob`**: componente utilitário para jobs de processamento por registro (com resume, pacing e retry).

## 4) Fluxo de dados (resumo)

1. Runner cria/configura um `Box`.
2. Pipeline executa jobs em ordem.
3. Cada job lê/escreve no `Box`.
4. O merge final gera a KB consolidada.

Em termos simples: **Jobs fazem o trabalho**, **Box guarda o estado**, **Pipeline coordena a execução**.

## 5) Leitura rápida: como os slides esclarecem o desenho técnico

- **Motivação (slides 3–5)** explica por que a pipeline não começa em “responder”, e sim em **construir/alinhar semântica**.
- **Hipótese e RQs (slides 7–8)** justificam as etapas de grounding, unpacking e bridge.
- **Metodologia (slide 9)** justifica o papel central das perguntas de competência.
- **Resultados (slides 13–17)** mostram o efeito esperado: perguntas refinadas levam a respostas mais relevantes para decisão.
