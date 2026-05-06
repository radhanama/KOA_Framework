# BNDES Test Run - v3

Data da documentacao: `2026-04-27`  
Escopo: registrar a rodada real mais recente da `v3 bndes`, ja com as etapas KOA adicionais, o pacote final de decisao e a camada comparativa de Q&A.

## 1. Objetivo deste documento

Este documento atualiza o antigo `BNDES_TEST_RUN` da v2 para refletir o comportamento da `v3`.

O foco aqui nao e apenas listar IDs ou contagens. A ideia e explicar:

1. o que cada etapa da v3 faz em linguagem natural;
2. como cada etapa funciona tecnicamente;
3. o que aconteceu nesta rodada concreta;
4. como um mesmo trecho contratual atravessa varias etapas ate virar criterio, grounding, resposta e decisao;
5. quais pontos melhoraram em relacao a v2 e quais problemas ainda seguem abertos.

## 2. O que mudou da v2 para a v3

A `v2` ja tinha um nucleo semantico forte:

- structural onboarding
- ontology bootstrap
- governed onboarding
- UFO projection
- requirements
- semantic bridge
- knowledge base
- semantic ground
- competency questions
- answers
- Q&A comparativo

A `v3` preserva isso e acrescenta explicitamente a parte KOA que antes faltava ou aparecia de forma implicita:

- `User intent`
- `Decision logic`
- `Data source analysis`
- `Decision list`
- `Alternative explanations`
- `Consistency`
- `KOA final return package`

Em outras palavras: a v2 ja construia conhecimento. A v3 tenta fechar tambem a parte decisoria do metodo.

## 3. Resumo da rodada validada

### 3.1 Ambiente

- Frontend local: `http://localhost:5174/`
- Backend local: `http://localhost:8001/`
- Health check: `http://localhost:8001/health`

### 3.2 Sessao usada

- Session id: `573c8fb0-f927-4d20-9804-fcaf40102e5d`
- Case name: `BNDES end-to-end validation`
- Provider: `openai`
- Modelo: `gpt-5.4-mini`
- Base ontology id: `ufo_service_contract_v2`
- Base ontology label: `UFO Service Contract Ontology v2`
- Ask the user when needed: `true`
- Created at: `2026-04-27T19:14:58.967086Z`

### 3.3 Corpus documental usado

Fonte selecionada:

- Source id: `bndes_end_to_end_validation_artifacts_uploaded_sources_cc05d82e_e8a9_43cf_a534_3569373dab96`
- Source name: `BNDES end-to-end validation`

Arquivos efetivamente usados:

1. `Contrato OCS 011_2022 - Zoom (Storage Huawei).pdf`
2. `Contrato OCS 005_2024 - Optimus System.pdf`
3. `Contrato OCS 008_2022 - Hitachi Vantara Storage.pdf`

Tamanhos observados na rodada:

- `OCS 005_2024`: `701437` bytes
- `OCS 008_2022`: `6463261` bytes
- `OCS 011_2022`: `9978909` bytes

### 3.4 User need e politicas decisorias

Foi usada a mesma familia de user need do caso BNDES que ja vinha sendo usada nas rodadas anteriores:

- contexto de risco operacional e risco a seguranca da informacao;
- definicao de informacao sensivel;
- definicao de sistemas principais de TI;
- categorias de criticidade;
- matriz de decisao;
- perguntas-base de seguranca da informacao;
- perguntas-base de LGPD.

Nesta rodada, tambem entraram politicas decisorias explicitas. Em termos praticos, elas pediam algo muito proximo disto:

- ausencia de evidencia nao deve virar resposta negativa automaticamente;
- conflitos entre evidencia favoravel e restritiva devem pedir confirmacao humana;
- evidencias contratuais explicitas devem ter prioridade;
- a UFO projection pode ser usada quando houver suporte formal suficiente;
- quando a LLM nao tiver seguranca, deve perguntar ao usuario;
- a resposta deve permanecer em portugues quando o corpus e o user need estiverem em portugues.

O `user_intent` final preservou:

- `16` perguntas explicitas;
- `8` politicas decisorias;
- `5` dimensoes de decisao;
- `3` outputs esperados.

## 4. Mapa das 18 etapas da v3

1. `Initial setup`
2. `User intent`
3. `Decision logic`
4. `Data source analysis`
5. `Structural onboarding`
6. `Ontology bootstrap`
7. `Governed onboarding`
8. `UFO projection`
9. `Requirements`
10. `Semantic bridge`
11. `Knowledge base`
12. `Semantic ground`
13. `Competency questions`
14. `Answers`
15. `Decision list`
16. `Alternative explanations`
17. `Consistency`
18. `Q&A`

## 5. Tabela rapida dos artifacts desta rodada

| Etapa | Job / Artifact id | Resultado principal |
|---|---|---|
| User intent | `35874d36-3bc3-456b-81ca-8c7ac98916d9` | intent decisorio explicito |
| Decision logic | `3e985ebf-61f5-463f-b6a5-b000b3eab348` | criterios, regras, entidades e restricoes |
| Data source analysis | `fda5a0ab-9db8-42d2-b66f-95e4165099e4` | fontes disponiveis, obrigatorias, faltantes e complementares |
| Structural onboarding | `e79bcdbb-bce5-4c08-94d7-5bb19e794702` | 3 contratos, 51 clausulas |
| Ontology bootstrap | `b3f79a64-3a8d-4b7b-9b0c-7e0c0653b31f` | TBox congelada para o caso |
| Governed onboarding | `f905e86a-bc9a-4ced-a359-20b4b8ad7704` | releitura guiada pelo bootstrap |
| UFO projection | `caa64020-a1b5-45d1-9e6a-746906bcb5d6` | entidades e relacoes formais UFO |
| Requirements | `cd57a267-6239-4b29-a0b9-4fb3c7fe51c2` | conceitos, questoes, entidades, condicoes |
| Semantic bridge | `85395a18-0a4e-4cf6-8995-5360f27eb3e2` | 16 criterios e 12 condicoes formais |
| Knowledge base | `3cf8f2ac-114a-44c5-9abe-208b4c6bbc86` | 57 evidencias consolidadas |
| Semantic ground | `ccf860b8-6072-4a73-afda-a693c7166a24` | grounding formal com gaps ainda abertos |
| Clarification cycle | `6a82f549-6ff7-4e8e-b10a-d8c40b6909ae` | 10 clarificacoes, 10 resolvidas |
| Competency questions | `780fdc29-a6eb-4af7-ab5f-b6f4d4d2285c` | 16 perguntas operacionais |
| Answers | `efb53499-1167-428c-8f8a-4899498c0c14` | 16 respostas deterministicas |
| Decision list | `112a510d-99b5-4e0f-9715-2eb3198a2ac1` | 5 alternativas decisorias |
| Alternative explanations | `52fab24d-db9f-4606-851f-a9796929552b` | 5 explicacoes por alternativa |
| Consistency / KOA final | `b8348d43-0117-4e06-a7cd-ebb82aa99ced` | pacote final KOA com status `inconsistent` |

## 6. Etapa por etapa

### 6.1 Initial setup

#### O que esta etapa faz

Ela cria a sessao, registra provider, modelo, API key, corpus, ontologia base e configuracoes de interacao humano-no-loop.

#### O que aconteceu nesta rodada

- sessao criada com `openai + gpt-5.4-mini`;
- ontologia base fixa `UFO Service Contract Ontology v2`;
- `ask the user when needed = true`;
- 3 PDFs carregados como corpus principal do caso.

#### Por que isso importa

Na v3, esse setup nao e mais apenas operacional. Ele passa a fazer parte do estado decisorio do caso, porque a partir daqui a sessao ja sabe:

- qual ontologia esta valendo;
- se a LLM pode ou nao perguntar ao humano;
- qual o conjunto de fontes que define o limite da analise.

### 6.2 User intent

#### O que esta etapa faz em linguagem natural

Ela tenta responder: "o que exatamente o usuario quer decidir com estes documentos?"

Em vez de deixar o sistema partir direto para clausulas e matching semantico, a v3 transforma o `user need` em um artefato explicito de intencao.

#### Como ela funciona tecnicamente

O texto do user need e quebrado em:

- objetivo principal;
- perguntas explicitas;
- dimensoes de decisao;
- outputs esperados;
- politicas fornecidas pelo usuario.

Esse artefato vira a base das etapas seguintes.

#### Resultado desta rodada

- Job id: `35874d36-3bc3-456b-81ca-8c7ac98916d9`
- `information_count = 20`
- `question_count = 16`
- `focus_count = 5`
- `decision_policies_count = 8`
- `decision_dimensions_count = 5`
- `requested_outputs_count = 3`

Resumo do artifact:

> o intent principal e construir uma decisao rastreavel sobre informacao sensivel, acesso administrativo, subcontratacao e direito de auditoria, preservando as perguntas explicitas do usuario e as politicas fornecidas

#### Exemplo concreto

Do user need grande sobre criticidade e seguranca da informacao, esta etapa preservou perguntas como:

- "O contrato envolve acesso a informacao sensivel ou dados pessoais?"
- "O contrato concede acesso administrativo ou privilegiado a recursos de TI?"
- "O contrato permite subcontratacao, cessao ou transferencia de execucao?"

Sem essa etapa, a v2 dependia mais de inferencia distribuida entre requirements, bridge e grounding. Na v3, a intencao fica explicita logo no inicio.

### 6.3 Decision logic

#### O que esta etapa faz em linguagem natural

Ela transforma a intencao do usuario em logica de decisao.

Se `User intent` responde "o que queremos decidir?", `Decision logic` responde "com base em que criterios e regras vamos decidir?".

#### Como ela funciona tecnicamente

O sistema gera:

- conceitos;
- entidades;
- relacoes;
- restricoes;
- criterios decisorios;
- regras explicitas.

As politicas fornecidas pelo usuario entram aqui como parte da logica do caso, nao apenas como comentario.

#### Resultado desta rodada

- Job id: `3e985ebf-61f5-463f-b6a5-b000b3eab348`
- `concept_count = 5`
- `criterion_count = 16`
- `rule_count = 19`
- `entity_count = 8`
- `relation_count = 6`
- `constraint_count = 5`

Resumo do artifact:

> a decision logic consolidou 16 criterios e 19 regras explicitas antes do ranking final das alternativas

#### Exemplo concreto

Conceitos que ficam claros nesta rodada:

- `sensitive_information`
- `administrative_access`
- `subcontracting`
- `audit_rights`
- `critical_process`

Esses conceitos depois aparecem:

- na `Semantic bridge`, como criterios e condicoes;
- no `Semantic ground`, como links formais a evidencias;
- em `Answers`, como respostas rastreaveis;
- em `Decision list`, como parte da classificacao final.

### 6.4 Data source analysis

#### O que esta etapa faz em linguagem natural

Ela pergunta: "temos fontes suficientes para decidir este caso com seguranca?"

Essa etapa e nova na v3 e cobre uma parte importante do KOA que a v2 nao deixava explicita.

#### Como ela funciona tecnicamente

O sistema separa:

- fontes disponiveis;
- fontes obrigatorias;
- fontes faltantes;
- fontes complementares.

Isso evita tratar "ausencia de evidencia" como se fosse "evidencia negativa".

#### Resultado desta rodada

- Job id: `fda5a0ab-9db8-42d2-b66f-95e4165099e4`
- `available_count = 5`
- `required_count = 6`
- `missing_count = 2`
- `complementary_count = 3`

Fontes disponiveis registradas:

1. Uploaded contract corpus
2. User need and user informations
3. User-supplied decision policies
4. Framework domain policy profile
5. UFO Service Contract Ontology v2

Fontes obrigatorias identificadas:

1. Corpus contratual principal
2. User need e contexto decisorio
3. Ontologia de dominio
4. Descricao tecnica de escopo e acesso
5. Mapa de processos criticos ou sistemas principais
6. Clausulas de sigilo, confidencialidade ou LGPD

Fontes faltantes nesta rodada:

1. `Descricao tecnica de escopo e acesso`
2. `Mapa de processos criticos ou sistemas principais`

#### Interpretacao

Isso explica, em parte, por que depois aparecem varios `ungrounded`, `underspecified` e `evidence_gap`. O sistema esta reconhecendo formalmente que certos julgamentos dependeriam de fontes que nao foram carregadas.

### 6.5 Structural onboarding

#### O que esta etapa faz em linguagem natural

Ela le os documentos e os segmenta em blocos contratuais reutilizaveis, normalmente clausulas.

#### Como ela funciona tecnicamente

Existe uma leitura estrutural deterministica que tenta encontrar cabecalhos, numeracao e secoes. Depois o sistema registra ambiguidades quando ha mais de um jeito plausivel de segmentar o documento.

Nesta rodada, a ambiguidade dominante foi:

- `clause_segmentation_strategy`

Isso significa: o texto poderia ser lido literalmente pelo numero bruto de cabecalhos detectados ou poderia ser condensado para manter apenas as clausulas principais do corpo contratual.

#### Resultado desta rodada

- Job id: `e79bcdbb-bce5-4c08-94d7-5bb19e794702`
- `file_count = 3`
- `clause_count total = 51`
- `ambiguities = 3`
- `disambiguation_events = 3`

Distribuicao por contrato:

- `contract_ocs_011_2022`: `20` clausulas, `text_length = 50372`
- `contract_ocs_005_2024`: `11` clausulas, `text_length = 23063`
- `contract_ocs_008_2022`: `20` clausulas, `text_length = 50376`

#### Como as ambiguidades foram resolvidas

Todas as 3 foram resolvidas por `llm_guardrail`:

- `OCS 011_2022`: deterministico `21`, LLM `20`, confianca `99%`
- `OCS 005_2024`: deterministico `12`, LLM `11`, confianca `98%`
- `OCS 008_2022`: deterministico `21`, LLM `20`, confianca `99%`

#### O que significa "most likely sections"

Quando a UI mostra "most likely sections", ela esta mostrando os cabecalhos que o sistema considera mais provaveis para representar o corpo principal do contrato, em vez de anexos ou blocos auxiliares.

Exemplo observado no `OCS 005_2024`:

- `1. OBJETO`
- `2. PRECO`
- `3. VIGENCIA`
- `4. PAGAMENTO`
- `5. PENALIDADES`

#### Exemplos de clausulas geradas

Exemplos do `OCS 005_2024`:

1. `1. OBJETO`
   - trata do servico de elaboracao de estudo tecnico para a nova plataforma de gerenciamento de aplicacoes em nuvem privada do BNDES;
2. `7. OBRIGACOES DA CONTRATADA`
   - concentra deveres contratuais e mais tarde reaparece em varios criterios da KB;
3. `9. GESTAO`
   - registra o gestor designado e a logica de acompanhamento, fiscalizacao e avaliacao da execucao.

### 6.6 Ontology bootstrap

#### O que esta etapa faz em linguagem natural

Ela escolhe os contratos "gold" que melhor representam o caso e, a partir deles, congela o vocabulrio operacional que sera usado dali em diante.

#### Como ela funciona tecnicamente

O bootstrap observa cobertura e diversidade do corpus para formar uma TBox especifica do caso.

Ele congela:

- tipos de fato permitidos;
- chaves de metadata permitidas;
- entidades canonicas;
- predicados condicionais canonicos.

#### Resultado desta rodada

- Job id: `b3f79a64-3a8d-4b7b-9b0c-7e0c0653b31f`
- Base ontology: `UFO Service Contract Ontology v2`
- Selection strategy: `coverage_and_diversity`
- `gold_contract_count = 3`
- `allowed_metadata_key_count = 13`
- `allowed_fact_type_count = 90`
- `canonical entity labels = 40`
- `canonical condition predicates = 34`

Gold contracts selecionados:

1. `contract_ocs_011_2022`
2. `contract_ocs_008_2022`
3. `contract_ocs_005_2024`

#### Como os scores foram calculados nesta rodada

Os scores observados vieram da combinacao de cobertura estrutural e riqueza do documento. O artifact registra explicitamente, por contrato:

- quantidade de clausulas extraidas;
- quantidade de metadata keys encontradas;
- tamanho do texto.

Scores desta rodada:

- `OCS 011_2022`: `63`
  - `20 clauses extracted`
  - `13 metadata keys found`
  - `text length 50372`
- `OCS 008_2022`: `63`
  - `20 clauses extracted`
  - `13 metadata keys found`
  - `text length 50376`
- `OCS 005_2024`: `45`
  - `11 clauses extracted`
  - `13 metadata keys found`
  - `text length 23063`

#### Exemplos uteis de leitura deste resultado

- Os 3 contratos entraram como gold porque, juntos, cobrem bem o caso.
- `OCS 011` e `OCS 008` pontuam mais alto porque sao mais longos e tem 20 clausulas cada.
- `OCS 005` pontua menos porque e mais curto, mas ainda assim foi mantido por diversidade e cobertura do caso.

#### Exemplos cruzados

Metadados concretos visiveis ao longo da rodada incluem coisas como:

- `contract_id`
- rotulo da clausula
- ordem da secao
- arquivo fonte
- ID de evidencia

Entidades canonicas ilustrativas do caso incluem:

- contratante
- contratado
- informacao sensivel
- dados pessoais
- subcontratacao
- fiscalizacao

Condicoes canonicas ilustrativas incluem:

- evidencia de informacao sensivel
- evidencia de acesso privilegiado
- regra de subcontratacao
- direito de auditoria
- suporte a processo critico

### 6.7 Governed onboarding

#### O que esta etapa faz em linguagem natural

Ela rele o material estrutural ja extraido, mas agora guiada pelo bootstrap. O objetivo e alinhar a leitura ao vocabulrio congelado do caso.

#### Como ela funciona tecnicamente

O governed onboarding usa o bootstrap como "guardrail semantico". Isso evita que uma leitura local do documento se afaste do vocabulrio e da cobertura que foram fixados como gold.

#### Resultado desta rodada

- Job id: `f905e86a-bc9a-4ced-a359-20b4b8ad7704`
- `file_count = 3`
- `clause_count total = 51`
- `ambiguity_issues = 3`
- `disambiguation_events = 3`
- `alignment_issues = 0`
- `ontology_bootstrap_job_id = b3f79a64-3a8d-4b7b-9b0c-7e0c0653b31f`

#### Leitura pratica

O fato de nao haver `alignment_issues` e um bom sinal. Quer dizer que, nesta rodada, a releitura guiada nao detectou desalinhamentos relevantes entre o corpus e o vocabulrio do bootstrap.

### 6.8 UFO projection

#### O que esta etapa faz em linguagem natural

Ela projeta o corpus contratual para dentro da ontologia UFO fixa usada pelo caso.

Em termos simples: o sistema tenta sair de "texto juridico" e chegar a "objetos formais como partes, papeis, deveres, permissoes, momentos juridicos e ativos protegidos".

#### Como ela funciona tecnicamente

A projection materializa fatos formais a partir do onboarding governado, respeitando a ontologia base e a TBox congelada.

#### Resultado desta rodada

- Job id: `caa64020-a1b5-45d1-9e6a-746906bcb5d6`
- `entity_count = 106`
- `relation_count = 147`

Breakdown observado:

- `legal_moments = 47`
- `duties = 34`
- `permissions = 4`
- `rights = 0`
- `service_commitments = 2`
- `protected_assets = 4`

#### Exemplo cruzado

A clausula `9. GESTAO` do `OCS 005_2024` ajuda a suportar o entendimento de que ha uma estrutura de acompanhamento e fiscalizacao do contrato. Esse tipo de leitura depois reaparece:

- na UFO projection, como papeis e deveres de acompanhamento;
- no semantic ground, como suporte para `audit_rights`;
- em `Answers`, como resposta suportada para o direito de auditoria/fiscalizacao.

### 6.9 Requirements

#### O que esta etapa faz em linguagem natural

Ela extrai do user need e dos contratos os conceitos e as molduras de perguntas que importam para o caso.

#### Como ela funciona tecnicamente

O extrator junta:

- o que o usuario explicitou como problema;
- o que os contratos sugerem como topicos relevantes;
- o que a ontologia e o bootstrap permitem formalizar.

#### Resultado desta rodada

- Job id: `cd57a267-6239-4b29-a0b9-4fb3c7fe51c2`
- `concept_count = 5`
- `question_count = 21`
- `entity_count = 8`
- `relation_count = 6`
- `condition_count = 5`
- `ambiguity_count = 1`

#### Por que sao 21 aqui e 16 depois

Esta etapa produziu `21` molduras de pergunta. Depois, a `Semantic bridge` consolidou sobreposicoes e eliminou redundancias, deixando `16` criterios operacionais realmente usados na camada de perguntas e respostas.

### 6.10 Semantic bridge

#### O que esta etapa faz em linguagem natural

Ela e a ponte entre:

- perguntas em linguagem natural;
- conceitos do caso;
- e condicoes formais testaveis.

#### Como ela funciona tecnicamente

Cada criterio da bridge costuma ter:

- uma pergunta;
- um conceito ou conjunto de conceitos;
- pistas semanticas;
- uma assinatura;
- condicoes formais que depois serao avaliadas no grounding.

#### Resultado desta rodada

- Job id: `85395a18-0a4e-4cf6-8995-5360f27eb3e2`
- `criterion_count = 16`
- `signature_count = 16`
- `condition_count = 12`
- `mapping_count = 16`
- `heuristic_notes_count = 1`

Criticos que sairam desta rodada:

- `criterion_001`
- `criterion_002`
- `criterion_003`
- `criterion_004`
- `criterion_005`
- `criterion_006`
- `criterion_007`
- `criterion_009`
- `criterion_011`
- `criterion_014`
- `criterion_015`
- `criterion_016`
- `criterion_017`
- `criterion_018`
- `criterion_019`
- `criterion_021`

#### Exemplos concretos

- `criterion_001`: informacao sensivel / dados pessoais
- `criterion_003`: subcontratacao, cessao ou transferencia de execucao
- `criterion_004`: direito de auditoria, fiscalizacao, inspecao ou verificacao

### 6.11 Knowledge base

#### O que esta etapa faz em linguagem natural

Ela consolida tudo em uma base reutilizavel:

- contratos
- criterios
- evidencias
- referencia cruzada entre clausulas e perguntas

#### Como ela funciona tecnicamente

Uma mesma clausula pode gerar mais de uma evidencia, porque pode suportar mais de um criterio.

#### Resultado desta rodada

- Knowledge base id: `3cf8f2ac-114a-44c5-9abe-208b4c6bbc86`
- `contract_count = 3`
- `criterion_count = 16`
- `evidence_count = 57`
- clausulas de origem no corpus: `51`

#### Exemplo cruzado importante

A clausula `7. OBRIGACOES DA CONTRATADA` do `OCS 005_2024` reaparece varias vezes ao longo da rodada porque ela ajuda a suportar mais de um eixo:

- obrigacoes contratuais;
- rastros de confidencialidade / protecao;
- elementos que se conectam a auditoria ou fiscalizacao.

Isso explica por que a KB pode ter mais evidencias do que clausulas brutas.

### 6.12 Semantic ground

#### O que esta etapa faz em linguagem natural

Ela tenta responder formalmente: "os criterios ficaram realmente sustentados pelas evidencias?"

#### Como ela funciona tecnicamente

O grounding conecta:

- semantic bridge
- knowledge base
- ontology bootstrap
- UFO projection
- e uma camada de politica de dominio

No fim, cada criterio recebe um veredito como:

- `grounded`
- `ungrounded`
- `contradictory`
- `underspecified`

#### Resultado desta rodada

- Job id: `ccf860b8-6072-4a73-afda-a693c7166a24`
- `link_count = 16`
- `closure_status = open_gap`
- `ambiguity_count = 1`
- `gap_count = 11`

Distribuicao de vereditos:

- `grounded = 4`
- `ungrounded = 8`
- `contradictory = 3`
- `underspecified = 1`

Distribuicao de gaps:

- `evidence_gap = 3`
- `conflict_gap = 3`
- `formalization_gap = 5`

Politica aplicada:

- `policy_profile_id = bndes_information_security`
- `policy_commitments_applied = 1`

#### Exemplos concretos

- `criterion_001` ficou `grounded`
  - o caso conseguiu ligar bem o tema de informacao sensivel / dados pessoais a evidencias contratuais;
- `criterion_003` ficou `contradictory`
  - surgiram sinais favoraveis e restritivos em torno de subcontratacao;
- `criterion_007` ficou `ungrounded`
  - faltou formalizacao suficiente para a condicao correspondente.

#### Como interpretar os vereditos

- `grounded`: ha suporte suficiente para fechar o criterio;
- `ungrounded`: nao houve suporte suficiente para fechar;
- `contradictory`: ha sinais relevantes em sentidos opostos;
- `underspecified`: existe alguma pista, mas a condicao formal ainda nao fecha bem.

#### Exemplo cruzado 1: dado pessoal / informacao sensivel

Esse eixo atravessa varias etapas:

1. aparece no `user need`;
2. entra no `user_intent`;
3. vira conceito em `decision_logic`;
4. vira criterio em `semantic_bridge`;
5. recebe evidencias na `knowledge_base`, inclusive a partir de clausulas de sigilo / protecao de dados;
6. fecha como `grounded` no `semantic_ground`;
7. vira resposta `supported` em `answers`.

#### Exemplo cruzado 2: subcontratacao

Esse e um dos melhores exemplos de por que a camada formal faz diferenca:

1. a pergunta existe no user need;
2. ela vira criterio na bridge;
3. a KB encontra clausulas que mencionam subcontratacao / cessao;
4. o grounding nao devolve simplesmente "sim" ou "nao";
5. ele detecta conflito semantico entre sinais favoraveis e restritivos;
6. isso aciona `conflict_gap` e o ciclo de clarificacao.

### 6.13 Clarification cycle

#### O que esta etapa faz em linguagem natural

Ela tenta fechar lacunas semanticas quando a pipeline nao consegue decidir sozinha com seguranca.

#### Como ela funciona tecnicamente

Cada gap gera um prompt de clarificacao. Alguns podem ser resolvidos automaticamente pela LLM quando a propria politica do caso ja aponta a melhor leitura. Outros exigem compromisso humano.

#### Resultado desta rodada

- Job id: `6a82f549-6ff7-4e8e-b10a-d8c40b6909ae`
- `prompt_count = 10`
- `resolved_prompt_count = 10`
- `open_count = 0`
- `auto_resolved = 8`
- `human_resolved = 2`

Categorias:

- `intent_ambiguity = 1`
- `evidence_gap = 3`
- `conflict_gap = 1`
- `formalization_gap = 5`

#### As 2 clarificacoes humanas desta rodada

1. `intent_ambiguity`
   - pergunta: `A quais conceitos, entidades ou obrigacoes contratuais estas perguntas devem ser ligadas?`
   - opcao escolhida: `Perguntar ao usuario antes de fechar o grounding.`
   - origem: `semantic_unpacking`

2. `conflict_gap`
   - pergunta: `Quando evidencias favoraveis e restritivas coexistem, como o framework deve resolver o conflito?`
   - opcao escolhida: `request_human_confirmation`
   - origem: `semantic_ground`
   - regra formal: `when supportive and restrictive evidence coexist for the same condition, keep the issue open and request human confirmation`

#### Observacao importante de UX

Nesta versao, o card mostrado na interface ja e tratado como a propria pergunta humana.

Ou seja: quando o usuario escolhe uma opcao, ele ja esta respondendo a clarificacao. O sistema nao abre uma segunda pergunta mais concreta sobre o caso.

Isso funciona tecnicamente, mas ainda e um ponto fraco de UX e metodologia. Para o tipo de uso que se quer aqui, o melhor seria:

- detectar o conflito concreto;
- mostrar as evidencias favoraveis e restritivas do caso;
- perguntar ao humano sobre aquele conflito especifico;
- e so depois rerodar `semantic_ground -> answers -> decision_list -> consistency -> q&a`.

Essa melhoria continua aberta.

### 6.14 Competency questions

#### O que esta etapa faz

Ela transforma a camada semantica em perguntas operacionais prontas para resposta.

#### Resultado desta rodada

- Job id: `780fdc29-a6eb-4af7-ab5f-b6f4d4d2285c`
- `question_count = 16`

Perguntas geradas:

1. O contrato envolve acesso a informacao sensivel ou dados pessoais?
2. O contrato concede acesso administrativo ou privilegiado a recursos de TI?
3. O contrato permite subcontratacao, cessao ou transferencia de execucao?
4. O contrato preve direito de auditoria, fiscalizacao, inspecao ou verificacao pelo BNDES?
5. O contrato apoia processo critico, sistema principal ou servico essencial?
6. Hospeda dados ou sistemas da empresa?
7. Opera identidade, redes, seguranca?
8. O prestador de servico tera acesso a informacoes sensiveis (dados pessoais, informacoes sigilosas)?
9. Havera colaboradores/mao de obra alocada no BNDES com acesso a ativos de TI do Banco?
10. A contratacao envolve o acesso fisico de colaboradores a instalacoes do Banco?
11. Ha acesso a areas com ativos criticos de TI (CPD, Shafts, salas de telecom)?
12. O prestador de servico pretende subcontratar os servicos?
13. Havera previsao contratual de direito de auditoria por parte do Banco?
14. Ha algum processo formalmente estabelecido para desativacao do prestador de servico e de garantia de exclusao segura de dados?
15. Havera previsao de apolice de seguro de responsabilidade civil pelo prestador de servico para mitigacao de riscos para o Banco?
16. Havera subcontratacao que envolva a transferencia de dados pessoais do terceiro para o subcontratado?

### 6.15 Answers

#### O que esta etapa faz

Ela responde as competency questions usando a base deterministica consolidada.

#### Resultado desta rodada

- Job id: `efb53499-1167-428c-8f8a-4899498c0c14`
- `answer_count = 16`
- `llm_enhancement_requested = false`
- `llm_enhancement_applied = false`

Distribuicao de status:

- `supported = 4`
- `partial = 9`
- `insufficient = 3`

Distribuicao de alinhamento:

- `direct = 16`
- `related = 0`
- `background = 0`

#### Leitura pratica

Alguns exemplos importantes:

- informacao sensivel / dados pessoais: `supported`
- direito de auditoria: `supported`
- subcontratacao: `insufficient` porque o grounding ficou contraditorio

#### Como ler os status

- `supported`: a cadeia formal e evidencial ficou forte;
- `partial`: ha suporte, mas ainda com lacunas ou fragilidades;
- `insufficient`: o sistema nao conseguiu fechar a resposta com seguranca.

### 6.16 Decision list

#### O que esta etapa faz em linguagem natural

Ela monta as alternativas decisorias finais do caso.

Aqui a v3 sai do nivel "pergunta-resposta" e tenta chegar ao nivel "alternativas de decisao ordenadas".

#### Como ela funciona tecnicamente

Ela combina:

- respostas deterministicas;
- logica de decisao;
- analise de fontes;
- e a intencao do usuario.

#### Resultado desta rodada

- Job id: `112a510d-99b5-4e0f-9715-2eb3198a2ac1`
- `item_count = 5`
- `recommended_decision_item_id = decision_high`

Alternativas produzidas:

1. `decision_insufficient`
   - label: `Evidencia insuficiente para classificar`
   - level: `insufficient`
   - rank: `1`
   - support_score: `1.0`
   - status: `alternative`
2. `decision_critical`
   - label: `Criticidade critica`
   - rank: `2`
   - support_score: `0.72`
   - status: `alternative`
3. `decision_medium`
   - label: `Criticidade media`
   - rank: `3`
   - support_score: `0.51`
   - status: `alternative`
4. `decision_high`
   - label: `Criticidade alta`
   - rank: `4`
   - support_score: `0.49`
   - status: `recommended`
5. `decision_low`
   - label: `Criticidade baixa`
   - rank: `5`
   - support_score: `0.0`
   - status: `rejected`

#### Observacao importante

Ha aqui uma tensao real que precisa ser analisada na v3:

- `decision_insufficient` aparece com maior `support_score` e rank `1`;
- mas a alternativa recomendada final saiu como `Criticidade alta`.

Isso pode ser efeito de uma camada decisoria que esta ponderando politica de dominio, thresholds ou interpretacao final acima do score bruto. Mesmo assim, e algo que merece revisao, porque a leitura do ranking e da recomendacao nao esta imediatamente intuitiva.

### 6.17 Alternative explanations

#### O que esta etapa faz

Ela explica cada item da decisao, nao apenas a resposta de cada pergunta.

Isso e importante porque o KOA nao quer so "respostas corretas", mas uma lista de alternativas acompanhada de justificativas.

#### Resultado desta rodada

- Job id: `52fab24d-db9f-4606-851f-a9796929552b`
- `explanation_count = 5`

Itens explicados:

- `Evidencia insuficiente para classificar`
- `Criticidade critica`
- `Criticidade media`
- `Criticidade alta`
- `Criticidade baixa`

#### Leitura pratica

Essas explicacoes sao a ponte entre:

- o nivel local das perguntas e evidencias;
- e o nivel global da classificacao final.

### 6.18 Consistency

#### O que esta etapa faz

Ela tenta responder: "a decisao final ficou logicamente consistente com o que a base formal conseguiu provar?"

Esta e a etapa que fecha o pacote KOA.

#### Como ela funciona tecnicamente

Ela consolida:

- `user_intent`
- `decision_list`
- `item_explanations`
- `consistency_status`

#### Resultado desta rodada

- Job id: `b8348d43-0117-4e06-a7cd-ebb82aa99ced`
- `consistency_status = inconsistent`
- `recommended_decision_item_id = decision_high`
- `decision_items = 5`
- `explanation_items = 5`

Resumo do pacote KOA:

> a alternativa recomendada foi `Criticidade alta` com `consistency_status = inconsistent` e `11` gaps formais no semantic ground

Exemplos de consistencia por item:

- `decision_insufficient`
  - `consistency_verdict = open_with_gaps`
  - `score = 0.65`
- `decision_high`
  - `consistency_verdict = inconsistent`
  - `score = 0.14`

Pacote final salvo em runtime:

- `/artifacts/generate_decision_consistency/b8348d43-0117-4e06-a7cd-ebb82aa99ced/koa_result.json`

#### Interpretacao

Isto e muito importante: a v3 nao "fingiu certeza". Ela chegou a uma recomendacao, mas tambem declarou formalmente que a consistencia final do fechamento ainda e problematica.

Isso e um sinal metodologico melhor do que simplesmente forcar uma resposta limpa.

### 6.19 Q&A comparativo

#### O que esta etapa faz

Ela executa um conjunto final de perguntas pensado para comparar:

- `Answer A`: retrieval + LLM apenas
- `Answer B`: pipeline semantica completa do framework

#### Como ela funciona tecnicamente

O preset observavel nesta rodada foi:

- `set_id = information_vs_knowledge_bndes`
- `title = Information vs knowledge comparison`

Descricao do preset:

> perguntas finais desenhadas para contrastar uma resposta de retrieval-only com o framework semantico completo no caso BNDES

As 20 perguntas do preset:

1. Which contracts have high cybersecurity criticality?
2. Which contracts involve privileged or administrative access to BNDES systems?
3. Which contracts most strongly indicate access to sensitive or confidential information?
4. Which contracts combine LGPD-related duties with operational service obligations?
5. Which contracts allow subcontracting and why does that matter for cybersecurity risk?
6. Which contracts provide explicit audit or inspection rights to BNDES?
7. Which contracts support critical business or infrastructure operations?
8. Which contracts create the strongest confidentiality obligations for the contractor?
9. Which contracts present the highest combination of access, critical service support, and data exposure?
10. Which contracts most clearly justify enhanced third-party risk review?
11. Which contracts mention both penalties and service-level enforcement mechanisms?
12. Which contracts indicate duties to protect personal data or regulated information?
13. Which contracts suggest continuity or long-term technical support obligations that increase dependency risk?
14. Which contracts most likely involve external personnel operating inside BNDES environments?
15. Which contracts should be prioritized if we want to review cybersecurity clauses first?
16. Which contracts show evidence of privileged support, maintenance, or administrative intervention?
17. Which contracts create the strongest case for classifying the supplier as operationally critical?
18. Which contracts are the best candidates for a high-criticality classification even if the text does not say that phrase explicitly?
19. Which contracts expose the biggest uncertainty because the relevant cybersecurity criteria must be constructed rather than directly retrieved?
20. Which contracts best illustrate the difference between retrieving clauses and constructing a grounded criticality judgment?

#### Observacoes importantes sobre esta etapa

- a rodada chegou ate o preset comparativo final;
- a comparacao tem papel demonstrativo muito forte, porque explicita a diferenca entre "recuperar clausulas" e "construir um julgamento fundamentado";
- porem, nesta versao, as respostas do preset ainda nao ficam persistidas como artifact proprio do backend;
- alem disso, o preset continua em ingles, mesmo com corpus e user need em portugues.

Essa e uma limitacao importante a registrar.

## 7. Tres cadeias cruzadas importantes

### 7.1 Cadeia 1: dado pessoal / informacao sensivel

1. O user need declara a importancia de informacao sensivel, LGPD e sistemas principais.
2. `User intent` preserva esse eixo como parte do objetivo principal do caso.
3. `Decision logic` transforma isso em conceito e criterio.
4. `Requirements` gera molduras de pergunta sobre acesso a dados pessoais e informacoes sigilosas.
5. `Semantic bridge` materializa isso em criterios como `criterion_001`.
6. `Knowledge base` liga clausulas relevantes de sigilo e protecao de dados a esse criterio.
7. `Semantic ground` fecha esse criterio como `grounded`.
8. `Answers` devolve resposta `supported`.
9. `Decision list` usa esse suporte como um dos fatores da classificacao final.

### 7.2 Cadeia 2: auditoria / fiscalizacao

1. O user need pergunta por direito de auditoria.
2. O `OCS 005_2024` tem uma clausula de `GESTAO` com rastros de acompanhamento, fiscalizacao e avaliacao.
3. A `UFO projection` transforma isso em deveres, papeis e momentos juridicos relevantes.
4. A `Knowledge base` registra evidencias a partir de `7. OBRIGACOES DA CONTRATADA` e `9. GESTAO`.
5. O `Semantic ground` reconhece `audit_rights` como `satisfied`.
6. `Answers` devolve resposta `supported`.

Aqui da para ver bem o ganho da cadeia semantica: a resposta nao vem apenas porque a palavra "auditoria" apareceu em um texto isolado, mas porque o sistema conectou clausulas, deveres, gestao e criterio formal.

### 7.3 Cadeia 3: subcontratacao e conflito

1. O user need quer saber se ha subcontratacao.
2. A `Semantic bridge` gera criterio especifico para isso.
3. A `Knowledge base` encontra evidencias em clausulas de cessao, sucessao e subcontratacao.
4. O `Semantic ground` detecta coexistencia de sinais favoraveis e restritivos.
5. Isso gera `conflict_gap`.
6. O `clarification cycle` pede compromisso humano sobre a politica de resolucao do conflito.
7. Mesmo apos essa clarificacao, o caso nao fecha como simplesmente "sim" ou "nao"; ele segue metodologicamente mais cauteloso.

Esse e um dos melhores exemplos de por que o framework e diferente de uma LLM solta.

## 8. O que funcionou bem nesta rodada

1. A v3 realmente executou o fluxo completo com as novas etapas KOA.
2. O pacote final `koa_result.json` foi gerado em runtime.
3. A pipeline preservou a rastreabilidade entre user need, criterios, evidencias, grounding, respostas e decisao.
4. A camada humano-no-loop foi usada de verdade.
5. O sistema nao colapsou ausencia de evidencia em resposta negativa de forma cega.
6. O sistema tambem nao escondeu os conflitos: ele os manteve explicitos.

## 9. O que continua problematico

1. O `consistency_status` final ainda saiu como `inconsistent`.
2. O `semantic_ground` terminou com `11` gaps formais e `closure_status = open_gap`.
3. O card de clarificacao ainda pergunta mais sobre politica geral do que sobre o conflito concreto do contrato.
4. O Q&A comparativo continua em ingles.
5. O preset comparativo nao persiste suas respostas como artifact proprio.
6. O ranking e a recomendacao em `Decision list` nao ficaram intuitivos, porque `decision_insufficient` aparece com score/rank mais altos, mas a recomendacao final saiu `Criticidade alta`.

## 10. O que a v3 prova em relacao ao KOA

Esta rodada mostra que a `v3 bndes` agora cobre explicitamente a parte do KOA que antes faltava:

- `User intent`
- `Decision logic`
- `Data source analysis`
- `Decision list`
- `Alternative explanations`
- `Consistency`
- `KOA final return package`

Ou seja: a v2 ja era boa na construcao semantica do conhecimento. A v3 passa a fechar tambem a camada decisoria e de retorno final do metodo.

## 11. Proximas melhorias recomendadas

1. Transformar clarificacoes humanas abstratas em perguntas concretas por criterio conflitado.
2. Persistir o resultado do preset comparativo de Q&A como artifact.
3. Traduzir integralmente o preset comparativo e os labels restantes para portugues.
4. Revisar a logica de recomendacao versus score/rank da `Decision list`.
5. Explorar melhor as `missing_data_sources` no fechamento final da consistencia.

## 12. Conclusao final desta rodada

A rodada da `v3 bndes` foi importante porque mostrou, em execucao real, que o sistema agora faz mais do que responder perguntas sobre contratos.

Ele:

- explicita a intencao do usuario;
- explicita a logica de decisao;
- reconhece fontes faltantes;
- constrói criterios e condicoes formais;
- pergunta ao humano quando necessario;
- monta alternativas de decisao;
- explica essas alternativas;
- e fecha tudo em um pacote final KOA.

Ao mesmo tempo, a rodada tambem mostrou honestamente onde o caso ainda nao fecha bem:

- ainda ha muitos gaps;
- ainda ha inconsistencia final;
- e a experiencia de clarificacao humana ainda precisa ficar mais concreta e orientada ao caso.

Em resumo: a `v3` avancou de forma real sobre a `v2`, mas ainda nao terminou seu trabalho. Ela esta mais fiel ao metodo, mais explicita e mais auditavel, mas ainda precisa evoluir no fechamento dos conflitos concretos e na consistencia final da decisao.
