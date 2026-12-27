# Caso: triagem de atendimentos da PUC-Rio

Início do registro: `2026-12-22`
Estado: piloto com dados reais de duas áreas (GSAD e GTEC), publicado num servidor interno de homologação da DSI. Nada é escrito no sistema de atendimentos.
Código da instância: `triagem-puc/`, no repositório interno `automacoes-agentes` da DSI/PUC-Rio, que usa este framework como dependência.

## 1. Objetivo deste documento

Registrar a implementação deste caso enquanto ela acontece: o que foi feito, como, por quê e com que resultado medido. Serve de base para um artigo sobre a aplicação do KOA a um domínio real, de alto volume e com vocabulário não pronto.

Convenções:

- todo número vem de uma medição com data, e o texto diz quando é estimativa;
- decisões ficam com o motivo;
- o que deu errado fica registrado com a correção.

Este repositório é público, então o documento não traz nomes de pessoas, endereços internos nem credenciais.

## 2. O problema

O sistema de atendimentos da PUC-Rio (AtendimentoPuc) recebe pedidos de alunos, professores e funcionários para cerca de **70 áreas**. O catálogo oficial tem **671 assuntos** e **1.672 motivos**. Pela numeração sequencial dos atendimentos, são **cerca de 13 mil por mês** no total (estimativa de 22/12/2026, seção 8).

A triagem é manual. Na área piloto (GSAD), **83%** dos atendimentos entram com o assunto genérico "ATENDIMENTO VIA E-MAIL / DIVERSOS", que não roteia nada.

Para cada atendimento, a decisão a apoiar é:

1. para qual **área** ele vai, com **assunto e motivo oficiais**;
2. **o que precisa ser feito** (liberar acesso, corrigir um dado, corrigir uma falha de tela...);
3. **quem consegue efetivar**: a pessoa que já fez aquilo, quem está configurado para tratar o assunto ou a área com a atribuição.

A indicação sempre vem com a evidência, isto é, os atendimentos anteriores que a sustentam.

## 3. Como o KOA foi aplicado

O método segue a dissertação do QuemPUC e este framework. A diferença central é que não há ontologia de domínio pronta: o vocabulário é **eleito** dos próprios atendimentos, como no KOA.

| Etapa do método | Implementação neste caso |
|---|---|
| Ontological unpacking (Decision Model) | Objetivo de decisão fixado: "o que precisa ser feito e quem efetiva". Tipos de pedido, modos de efetivação e papéis definidos à mão. |
| TBox bootstrapping | O LLM lê cerca de 200 atendimentos-ouro, escolhidos em round-robin por quem concluiu (cobertura e diversidade), com rótulos abertos. A consolidação elege o catálogo fechado de ações, sistemas e áreas e o congela com versão. |
| Semantic onboarding (FKM) | Cada atendimento vira fatos sob o vocabulário congelado. A abertura gera a ação `PEDIDA`; a conclusão gera `FEITA` ou `CABE_A_OUTRO`. Cada fato traz a fonte e um trecho literal conferido contra o texto (*source linking*). Rótulo fora do catálogo vira ação acrescida, que vale menos e entra na fila de curadoria. |
| Curadoria | Rótulos acrescidos que se repetem viram alias de uma ação do catálogo, ação nova ou descarte. O alias passa a contar como evidência do canônico **sem reextrair** nada. |
| Semantic bridging | Regras em Cypher derivam `(Pessoa)-[:EFETIVA]->(Acao)` e `(Acao)-[:ATRIBUIDA_A]->(Area)`. Quem concluiu vem do dado estruturado, não do LLM. |
| Taxonomia de autoridade | O catálogo oficial (áreas → assuntos → motivos, e quem está configurado para tratar) é o vocabulário de autoridade, como a ontologia de domínio na dissertação. Uma taxonomia por área agrupa os objetos extraídos em assuntos. Ela cresce de cima para baixo (semente) e de baixo para cima (forma normalizada, depois especialização por regra e, só no que sobrar, o LLM), sempre com a origem de cada aresta. |
| Exploração | A triagem lê só a abertura, extrai as ações pedidas e consulta o grafo. Devolve um de quatro estados: S (alguém ativo já efetivou 3 vezes ou mais), P (evidência parcial), C (cabe a outra área) ou U (sem evidência: triagem humana). A avaliação é *leave-one-out* e temporal, com só evidência anterior à abertura. |

As regras ficam em Cypher, no próprio grafo (Neo4j), e não em Prolog.

**Pipelines (instância do `koa.workflows.pipeline`).** São três:

1. **Construção** de uma área: `setup → artifact_selection → tbox_bootstrapping → abox_generation → ontology_projection → formal_knowledge_model → authority_catalog → linha_do_tempo → taxonomy_bootstrapping → taxonomy_growth → semantic_bridge → decisoes → knowledge_exploration → competency_questions → persistir_estado`.
2. **Ingestão incremental**: só o que mudou desde a última rodada.
3. **Triagem online**: `entrada → leitura → roteamento → classificação → quem_resolve`, um pedido por vez, chamada pela API da tela.

Para a ingestão incremental, este caso levou três peças ao framework (branch `feat/ingestao-incremental`):

- `PipelineState`: partições construídas e cursor por fonte, num JSON gravado de forma atômica;
- `DocumentSource` com id e assinatura por documento, para reextrair só o que mudou;
- `FileArtifactStore`, para instâncias sem banco.

## 4. Decisões de desenho e por quê

1. **Dois níveis: área e pessoa.** O roteador escolhe área, assunto e motivo oficiais. Dentro da área, o nível de pessoa usa o grafo. Cada nível tem a sua avaliação.
2. **Vocabulário congelado e versionado, estendido por área.** A primeira área elege o catálogo, e as seguintes o estendem numa versão compatível, então nada extraído é refeito. A extensão é **por área e por fusão**, depois do incidente da seção 7.1.
3. **Competências.** Cada ação do catálogo é descrita como competência: o que é, o que **não** é (e qual é a outra), a natureza (técnica, acesso, negócio, orientação), o objeto, o dono e quem faz. O dono decide a área sozinho só quando foi definido pela equipe, ou quando é evidente **e** a natureza é técnica ou de acesso. Nos outros casos, só avisa, porque a evidência é vista de dentro da área.
4. **Checagem de fatos-chave.** O roteador declara os fatos-chave (tipo, natureza, sistema, tela) **antes** de escolher a área. Uma checagem confere esses fatos contra a leitura e contra os donos de sistema declarados. Motivação: um erro numa tela de boleto ia para a área financeira pela palavra "boleto", e um bug de tela é do dono do sistema.
5. **Decisões da equipe como fonte mais forte, num registro só de acréscimos.** Quem resolve o quê, o que cada área não trata e a matriz de responsabilidade são eventos com data. Nada é apagado; revogar é um evento novo. O estado em qualquer data é a dobra dos eventos até ela, o que mantém o teste temporal honesto.
6. **Aprender com recusas.** Quando uma área devolve o atendimento ("não é comigo"), a recusa vira evidência contra mandar o mesmo tipo de pedido para lá. Decisões explícitas travam; o histórico só avisa.
7. **Peso por data.** Quem assumiu recentemente sobe, e quem parou de resolver desce.
8. **Grupo de retirada.** Em vez de uma pessoa só, o atendimento fica pendente para quem mais resolve aquele tipo, com a chefia vendo. Quem pegar primeiro fica com ele. Ausência e desligamento tiram a pessoa do grupo; férias, não.
9. **Perfil de cada equipe** (o que é, faz, não faz e de que sistemas é dona). O declarado pela equipe vale mais que o inferido pelo LLM a partir do catálogo e das recusas.
10. **Cache do LLM pelo hash do prompt.** Mudou um perfil, um dono de sistema ou o catálogo, a rota é refeita. O mesmo texto com o mesmo prompt não paga o LLM de novo.
11. **LLM isolado e com saída estruturada.** O CLI roda sem ferramentas, hooks, MCP nem configurações do usuário, com JSON Schema na saída.

## 5. Resultados medidos

**Roteamento entre duas áreas (22/12/2026).** Cada atendimento cruzado entra como aberto na área que o recusou.

| Grupo | LLM sozinho | Final (checagem + competências) |
|---|---|---|
| 100 da GTEC | 97% | 98% |
| 100 da GSAD | 97% | 99% |
| GTEC recusou → terminou na GSAD (41) | 85% | 90% |
| GSAD recusou → terminou na GTEC (15) | 20% | 46% |

Outras medições:

- **Perfis das equipes no prompt** (21/12/2026, LLM sozinho): 143 → 145 de 150 mantidos na área, e 2 → 3 de 47 transferidos com destino certo.
- **Ancoragem das ações pedidas no catálogo de competências:** de 68% para 98%.
- **Quem resolve (pessoa):** 50% de acerto.
  - Em 69% dos erros, a pessoa certa estava no grupo de retirada.
  - 59% dos erros são de ordem entre candidatos.
- **Prompt enxuto do roteador** (22/12/2026): sem os assuntos inativos (nunca escolhidos em 559 rotas) e sem a marca de confiança dos perfis, o prompt ficou 11,7% menor. Nos mesmos 256 casos, o acerto final passou de 241 para 242. Os 5 casos que mudaram ficam dentro da variação do modelo.

## 6. Interface

As telas separam o trabalho:

- **Triagem:** o pedido, para onde vai, os fatos-chave e quem resolve, com o grupo de retirada, e a árvore de decisão do pedido, com as consultas ao grafo (seção 10.11);
- **Competências:** o catálogo, com dono e natureza;
- **Matriz de responsabilidade:** módulo × tipo de pedido → área;
- **Equipes:** perfil declarado ou inferido, e quem faz a triagem da área;
- **Decisões:** o registro de eventos.

Cada ação na tela grava uma decisão da equipe, que passa a valer na hora. A API (FastAPI) fica separada do front (Next.js, no padrão visual institucional da DSI).

## 7. Publicação e o que deu errado

**Arquitetura.** Um container com o front e a API, publicado por pipeline de CI no padrão dos serviços da equipe: build da imagem, registry interno, Docker Compose e proxy reverso. O grafo fica num Neo4j compartilhado do servidor, recriado para este caso. Os dados (extrações, coletas e caches do LLM) ficam num volume, semeado a partir de um ambiente de trabalho do autor.

Os problemas, todos de ambiente e nenhum do método:

1. **A consolidação substituiu o vocabulário inteiro.** Ao estender para a segunda área, ela recebeu o vocabulário todo e reagrupou as competências da primeira; 24 sumiram por fusão. Correção:
   - restaurar a versão guardada;
   - consolidar **por área**, só com as ações que a área usa e que não são competência de outra;
   - **fundir** o resultado no vocabulário.

   Lição para o framework: consolidação incremental precisa respeitar a partição.
2. **A regra do dono do sistema por módulo** mandava pedidos de acesso de sistemas de uma área para a outra, porque objetos genéricos ("acesso", "senha") existem nas duas taxonomias. Uma das áreas caiu de 98% para 94%. Correção: o dono vem do sistema citado, e o módulo só decide quando é inequívoco.
3. **Dependências que só existiam na máquina do autor.** Três delas:
   - o framework com mudanças sem commit;
   - um cliente da API do sistema de atendimentos num projeto irmão não versionado;
   - fontes padrão apontando para dados desse projeto irmão.

   Tudo funcionava localmente. Correção: versionar, fixar o framework num commit publicado e testar com a **mesma montagem da imagem** (só arquivos versionados, ambiente limpo) antes de publicar.
4. **O agente de CI não enxergava o ambiente de trabalho**, que roda num Docker rootless de outro usuário. Correção: a semente é lida da pasta do ambiente no disco do servidor.
5. **`cp -n` do BusyBox** pula um diretório de destino que já existe, sem erro. A semente passou a acrescentar só as pastas de primeiro nível que faltam, com mensagem em cada passo.
6. **Credencial do LLM.** Não havia chave de API. A instância usa o token de assinatura que as outras automações da equipe já usam, e por isso consome cota em vez de ser cobrada por token.

## 8. Custo

Medido (valores que o CLI calcula a preço de API):

- **Construção de uma área:** US$ 5,53 para 406 atendimentos, ou **US$ 0,014 por atendimento** (Sonnet), incluindo extração, taxonomia e competências.
- **Triagem online de um texto novo:** a estimativa do CLI variou de US$ 0,36 (local, antes do prompt enxuto) a US$ 0,018 (servidor, depois dele), no mesmo dia. A diferença ainda não está explicada. O registro de uso por chamada da seção 9 separa cache, entrada e saída e deve explicá-la.

Estimativa para a PUC inteira, 6 meses:

- **Volume:** o número do atendimento é uma sequência do sistema todo. De 15/06 a 21/12/2026, ele avançou cerca de **79 mil**, e a área piloto abriu 1.238 nesse período (1,6%). Se a sequência contar algo além de atendimentos, 79 mil é um teto.
- **LLM:** cerca de **US$ 1.100** com Sonnet a preço de API.
- **O que pesa mais que o dinheiro:**
  - **acesso:** a identidade usada só enxerga uma área;
  - **prompt da extração:** ele leva o catálogo inteiro de competências, cerca de 25 mil tokens para 198 competências de duas áreas, e com 70 áreas ficaria umas 30 vezes maior;
  - **tamanho do grafo:** cerca de 150 KB por atendimento, ou uns 12 GB para 79 mil.

## 9. Experimento: calibração do extrator para custo (em andamento)

**Pergunta.** Um modelo mais leve, ou menos raciocínio, mantém a qualidade da extração a uma fração do custo?

**Gabarito independente**, sem LLM-juiz. São os atendimentos da área piloto em que a triadora trocou o assunto genérico por um que diz o tipo do pedido:

| Troca da triadora | Tipo esperado |
|---|---|
| ERRO | `ERRO_SISTEMA` |
| DÚVIDA | `DUVIDA_ORIENTACAO` |
| AJUSTE DB | `CORRECAO_DADO` |
| EXTRAÇÃO DE DADOS | `RELATORIO_EXTRACAO` |

São 656 casos. A partir deles, duas amostras estratificadas e disjuntas de 120: afinação e validação. A extração é a completa (abertura, conclusão e linha do tempo), a mesma da importação.

**Critério, fixado antes de rodar:**

- **Métrica principal:** acurácia do tipo de pedido contra o gabarito, na amostra de afinação.
- **Piso de ruído:** a diferença entre duas rodadas do Sonnet padrão nos mesmos casos (mínimo de 2 pontos percentuais).
- **Escolhida:** a combinação de menor custo por atendimento que cumpra as duas condições:
  - acurácia de no mínimo a do Sonnet menos o piso;
  - ancoragem (ações pedidas no catálogo) de no mínimo a do Sonnet menos 3 pontos.

  Em caso de empate, vale a de maior acurácia.
- **Validação:** a escolhida e o Sonnet padrão rodam na amostra separada. A escolhida é aprovada se ficar dentro dos mesmos limites.

**Combinações testadas:**

- Sonnet padrão, duas vezes (para o piso de ruído);
- Sonnet com esforço baixo;
- Haiku com cada uma das três variantes de instrução: padrão, "central" (a primeira ação é a principal) e "conter" (no máximo 2 ações e preferência pelo catálogo);
- Haiku com esforço baixo;
- Haiku com lote de 16 em vez de 8.

**Afinação (22/12/2026, 120 casos por combinação).** O "Sonnet" do CLI foi o `claude-sonnet-5-6`; o CLI também usa um pouco de Haiku numa tarefa auxiliar (menos de 1 centavo por combinação). Custos a preço de API. A coluna "= Sonnet A" é a coincidência da ação principal com a da primeira rodada do Sonnet, que serve de referência e não de gabarito.

| Combinação | Tipo correto | Ancoragem | = Sonnet A | US$ por atendimento | Saída (tokens/atend.) | Gravação no cache (tokens/atend.) |
|---|---|---|---|---|---|---|
| Sonnet padrão (A) | 45,8% | 93,7% | 100% | 0,0111 | 539 | 1.303 |
| Sonnet padrão (B) | 47,5% | 88,7% | 85,8% | 0,0063 | 529 | 83 |
| Sonnet, esforço baixo | 47,5% | 85,6% | 81,7% | 0,0053 | 434 | 83 |
| Haiku padrão | 50,0% | 92,8% | 70,8% | 0,0013 | 1.445 | 2.047 |
| Haiku "central" | 50,0% | 93,1% | 70,0% | 0,0012 | 1.482 | 1.631 |
| Haiku "conter" | 49,2% | 95,1% | 74,2% | 0,0012 | 1.496 | 1.714 |
| **Haiku, esforço baixo** | **49,2%** | **91,5%** | 65,8% | **0,0007** | 1.084 | 86 |
| Haiku, lote 16 | 49,2% | 89,7% | 65,8% | 0,0008 | 1.158 | 690 |

**Aplicação do critério:**

- **Piso de ruído:** 2 pontos, porque as duas rodadas do Sonnet deram 45,8% e 47,5%.
- **Mínimos:** acurácia de 43,8% e ancoragem de 90,7%.
- **Passam:** as quatro variantes do Haiku com lote 8.
- **Não passam, pela ancoragem:** Sonnet com esforço baixo, Haiku com lote 16 e o próprio Sonnet B.
- **Escolhida:** **Haiku 5.5 com esforço baixo**, a mais barata entre as que passam.

**Observações:**

1. **O gabarito tem um teto baixo.** Os dois modelos erram do mesmo jeito, com matrizes de confusão quase iguais: classificam como `ERRO_SISTEMA` boa parte do que a triadora rotulou DÚVIDA ou AJUSTE DB depois de investigar. A abertura descreve um erro; a investigação mostra que era dúvida ou ajuste de dado. Os ~50% medem o quanto o texto de abertura antecipa a classificação humana, não só o modelo. Para o artigo, isso vale como resultado: o tipo de pedido lido do texto e o tipo decidido pela área divergem em metade dos casos.
2. **O cache pesa tanto quanto o modelo.** A rodada A do Sonnet pagou a gravação do prompt de 25 mil tokens; a B o encontrou em cache e custou 43% menos. Com o cache quente, a comparação justa é **US$ 0,0053–0,0063 (Sonnet) contra US$ 0,0007 (Haiku, esforço baixo)**, ou cerca de 8 vezes menos.
3. **O que domina o custo é a saída.** O Haiku gera 2 a 3 vezes mais tokens de saída que o Sonnet, mas cada token custa 20 vezes menos. O esforço baixo corta 25% da saída do Haiku.
4. **A ancoragem oscila 5 pontos entre duas rodadas do mesmo Sonnet.** Isso é mais que a tolerância de 3 pontos fixada antes. A tolerância fica como foi fixada, com a ressalva registrada.
5. **A ação principal diverge mais no Haiku.** Ela coincide com a do Sonnet A em 66% dos casos, contra 86% do Sonnet B. Essa métrica não estava no critério, mas é o principal risco para as etapas seguintes (competência e quem resolve). Antes de trocar o modelo em produção, vale medir o efeito nelas.

**Validação (22/12/2026, amostra separada de 120 casos).** As duas rodadas começaram com o cache frio, então os custos são comparáveis.

| Combinação | Tipo correto | Ancoragem | = Sonnet | US$ por atendimento | Saída (tokens/atend.) |
|---|---|---|---|---|---|
| Sonnet padrão | 48,3% | 93,7% | 100% | 0,0102 | 556 |
| Haiku 5.5, esforço baixo | 49,2% | 93,7% | 68,3% | 0,00084 | 1.012 |

O Haiku com esforço baixo foi **aprovado**: tem acurácia acima do mínimo de 46,3% e ancoragem acima do mínimo de 90,7%, a **cerca de 1/12 do custo**. A divergência na ação principal se repetiu (68%, contra 66% na afinação), então ela é estável e não ruído.

**Conclusão e próximo passo.** Para a extração, o critério prévio aprova trocar o Sonnet pelo Haiku 5.5 com esforço baixo:

| Volume | Sonnet | Haiku, esforço baixo |
|---|---|---|
| 79 mil atendimentos (6 meses da PUC) | US$ 400–800 | **US$ 55–66** |

Antes da troca em produção, faltava medir o efeito da ação principal diferente nas etapas que a usam: competência, checagem e quem resolve. O critério olhou só a extração.

**Efeito nas etapas seguintes (23/12/2026).** O grafo e as rotas do LLM ficam fixos, e muda só a leitura da abertura. Duas medições:

- **Quem resolve:** os 150 concluídos mais recentes, no modo temporal.
- **Roteamento final:** os 256 casos das duas áreas.

A segunda rodada do Sonnet dá o piso de ruído.

| Leitura da abertura | Pessoa certa (150) | Quem resolveu estava no grupo | Roteamento final (256) | US$ por leitura |
|---|---|---|---|---|
| Sonnet, rodada A | 56 (37%) | 97/121 (80%) | 242 | (cache) |
| Sonnet, rodada B | 57 (38%) | 95/120 (79%) | 236 | 0,0090 |
| Haiku 5.5, esforço baixo | 53 (35%) | 96/121 (79%) | 236 | 0,00064 |

Leitura dos números:

- **Roteamento final:** a diferença do Haiku é **ruído**, porque o próprio Sonnet oscilou 6 casos entre duas rodadas.
- **Grupo de retirada:** igual nos três.
- **Pessoa certa:** o Haiku fica 3 a 4 casos abaixo (cerca de 2 pontos), e o Sonnet variou só 1 caso entre as rodadas. É uma perda pequena, mas aparentemente real.

O roteamento final oscilar 6 casos só por rodar o mesmo modelo de novo é, por si, um resultado: a checagem posterior ao LLM é sensível à leitura. Medições com diferença menor que isso não distinguem configurações.

**Ainda não medido:** o grafo construído a partir de extrações do Haiku. A evidência de quem efetiva vem da conclusão, e esta medição manteve o grafo construído com Sonnet.

**Sonnet "sem thinking" (23/12/2026, amostra de afinação).** Pergunta: tirar o raciocínio do Sonnet bastaria para baratear, sem trocar de modelo? O CLI oferece duas chaves para isso (`alwaysThinkingEnabled=false` e `MAX_THINKING_TOKENS=0`). Com as duas ligadas, o modelo continuou emitindo o bloco de raciocínio. O Sonnet 5.6 tem raciocínio adaptativo, e as chaves não o desligam.

| Combinação | Tipo correto | Ancoragem | = Sonnet A | US$ por atendimento | Saída (tokens/atend.) |
|---|---|---|---|---|---|
| Sonnet "sem thinking" | 45,8% | 90,3% | 86,7% | 0,0097 | 540 |

A saída ficou igual à do Sonnet padrão (539), e a qualidade ficou dentro do ruído das duas rodadas do Sonnet. O custo mais alto que o da rodada B vem do cache: mudar a configuração mudou o prefixo, e o prompt foi gravado de novo. Conclusão: nesta tarefa o Sonnet quase não raciocina. A saída é o próprio JSON da extração, e o que encarece é o preço por token do modelo, não o raciocínio. Desligar o raciocínio não substitui a troca de modelo.

**Modelos de outro fornecedor (23/12/2026, amostra de afinação).** Mesma amostra, mesmo prompt, mesmo schema e mesmo critério, agora com modelos GPT. Não havia chave de API da OpenAI. As chamadas passaram pelo Codex CLI com uma assinatura ChatGPT (plano Team), isolado como o CLI do Claude: sem hooks, sem MCP, sem shell, sessão efêmera, sandbox só de leitura numa pasta vazia, prompt de sistema no lugar das instruções do modelo e saída por schema estrito. O schema da extração já era estrito (todos os campos obrigatórios, sem propriedades extras), então não mudou. A assinatura não informa custo; o valor abaixo aplica aos tokens de cada chamada a tarifa oficial da API (contexto curto, processamento padrão).

Os detalhes de operação também viraram resultado:

- o servidor recusa modelos novos para clientes antigos do Codex;
- a família GPT-5 original foi desligada em 11/12/2026;
- o Codex soma umas 6 mil tokens de instruções próprias a cada chamada, então chamar a API direto sairia uns 20% mais barato.

| Combinação | Tipo correto | Ancoragem | = Sonnet A | US$ por atendimento | Saída (tokens/atend.) |
|---|---|---|---|---|---|
| gpt-6-luna, esforço baixo | 46,7% | 89,8% | 50,8% | 0,00040 | 221 |
| gpt-6-luna, esforço baixo, "conter" | 50,8% | 90,2% | 49,2% | 0,00035 | 213 |
| gpt-6-luna, esforço baixo, "central" | 50,0% | 87,0% | 50,8% | 0,00040 | 215 |
| gpt-6-luna, esforço médio | 49,2% | 83,7% | 52,5% | 0,00044 | 223 |
| gpt-5.6-luna, esforço baixo | 53,3% | 76,4% | 51,7% | 0,00107 | 255 |
| gpt-6.1-terra, esforço baixo | 45,8% | 74,4% | 61,7% | 0,00341 | 206 |
| gpt-6.2-sol, esforço baixo | 45,8% | 85,6% | 78,3% | 0,00830 | 306 |
| gpt-6.2-sol, esforço médio | 45,8% | 85,6% | 75,0% | 0,00827 | 346 |
| gpt-6.1-sol, esforço baixo | 47,5% | 86,0% | 73,3% | 0,00903 | 213 |
| gpt-6-sol, esforço baixo | 51,7% | 78,9% | 61,7% | 0,00541 | 213 |
| gpt-5.6-terra, esforço baixo | 51,7% | 79,5% | 61,7% | 0,00801 | 294 |
| gpt-5.6-sol, esforço baixo | 53,3% | 86,0% | 65,0% | 0,01996 | 293 |

Leitura:

- **Nenhuma combinação GPT passa no critério.** Todas atingem a acurácia mínima, mas nenhuma chega à ancoragem mínima de 90,7%. A mais próxima é o gpt-6-luna com a variante "conter" (90,2%).
- **Por que ancoram menos:** não é erro de formato. São ações novas propostas pelo modelo. Entre as ações pedidas, o Sonnet propôs 8 novas em 126 e o Haiku com esforço baixo, 11 em 129. Os GPT propuseram de 13 (gpt-6-luna) a 32 (gpt-6.1-terra). Eles encaixam menos o pedido no catálogo existente.
- **Ação principal:** o gpt-6-luna coincide com o Sonnet em só metade dos casos, contra dois terços no Haiku. No Haiku, essa divergência já custava cerca de 2 pontos em quem resolve.
- **Modelos mais antigos acertam mais o tipo** (51% a 53%), mas ancoram menos e custam de 8 a 28 vezes o Haiku com esforço baixo.
- **No GPT, o custo é dominado pela entrada,** porque a saída é curta (cerca de 220 tokens por atendimento, contra 1.084 do Haiku). Nos modelos Claude, a saída domina.
- **Economia possível:** o gpt-6-luna custaria cerca de metade do Haiku com esforço baixo. Nos 79 mil atendimentos de 6 meses, isso daria uns US$ 25 a 35 contra US$ 55 a 66. São uns US$ 30 de diferença no total, com qualidade abaixo do critério, divergência maior na ação principal e um segundo fornecedor para contratar. Pelo critério e pelo custo absoluto, a escolha continua sendo o Haiku 5.5 com esforço baixo.

**Afinação do prompt para os modelos baratos (23/12/2026).** Antes de afinar, o diagnóstico: das ações fora do catálogo propostas pelos modelos baratos na amostra de afinação (66 rótulos, 126 ocorrências), só cerca de 10 eram sinônimos mal encaixados — o resto é lacuna real do catálogo (ver abaixo). O que o prompt pode corrigir é o encaixe. Nova variante **"ancorar"**, que une a contenção da "conter" à instrução de releitura: *no máximo 2 ações por atendimento; antes de criar `NOVA:`, releia o catálogo procurando uma ação que cubra o pedido com outro nome — os sinônimos contam, e o id certo pode usar outro verbo ou outro objeto próximo; crie `NOVA:` só quando nenhuma ação existente cobre.*

| Combinação | Tipo correto | Ancoragem | = Sonnet | US$ por atendimento |
|---|---|---|---|---|
| Haiku low (afinação / validação) | 49,2% / 49,2% | 91,5% / 93,7% | 65,8% / 68,3% | 0,0007 / 0,00084 |
| **Haiku low "ancorar"** (afinação / validação) | 49,2% / **51,7%** | **95,1% / 97,5%** | 68,3% / 70,0% | 0,00092 / **0,00086** |
| gpt-6-luna low "ancorar" (afinação / validação) | 45,0% / 48,3% | 90,9% / **85,0%** | 55,0% / 49,2% | 0,00041 / 0,00028 |

- **O Haiku com "ancorar" é o novo escolhido.** Na validação ficou acima do próprio Sonnet nas duas métricas (51,7% contra 48,3% no tipo; 97,5% contra 93,7% na ancoragem), com o mesmo custo do Haiku low em regime (a diferença da afinação era a gravação do prompt novo no cache). A melhora é estável nas duas amostras.
- **O gpt-6-luna "ancorar" passou na afinação (90,9%) e caiu na validação (85,0%).** A margem de 0,2 ponto era ajuste do prompt à amostra de afinação, e a amostra separada pegou exatamente isso. É o protocolo funcionando: sem a validação, a conclusão teria sido trocar de fornecedor com base em overfitting de prompt.
- Lição de método: variante de prompt também é hiperparâmetro — afinar prompt na amostra de afinação exige validar na separada, como qualquer outra escolha.

**As ações "novas" como matéria-prima do catálogo (23/12/2026).** A ancoragem mede o encaixe no catálogo atual, e parte do que ela pune não é erro do modelo: é lacuna do catálogo. Consolidando as ações fora do catálogo de todas as rodadas de calibração (175 rótulos distintos): 2 foram propostas pelas três famílias de modelo (Sonnet, Haiku e GPT) de forma independente — lacunas quase certas —, 20 por duas famílias, e 12 vieram só dos modelos baratos, sem nada parecido na fila oficial de curadoria (774 rótulos de produção, do Sonnet). Ou seja, modelos diferentes tropeçam em lacunas diferentes, e um modelo barato que "inventa mais" também **encontra mais**: a concordância entre famílias vira um ranqueador de candidatas que o fluxo de curadoria existente (alias / promover / descartar) consome. O custo marginal é zero, porque as extrações já foram pagas pela calibração.

## 10. Catálogo vivo: sinônimos, temas e a curadoria (23/12/2026)

Pergunta que abriu esta parte: o catálogo de ações deve crescer sempre que um atendimento traz algo novo; como fazer isso sem que a mesma coisa entre com vários nomes, e como manter as ações agrupadas por tema? Cinco frentes em paralelo: revisão do código do fluxo de acrescidos, auditoria das decisões da curadoria, experimento de embedding, e duas pesquisas de literatura (mais uma sobre como a ontologia de referência da dissertação foi construída).

### 10.1 O que foi medido

**A base usa uma fração do histórico que já está coletado.** Da área piloto há 10.278 atendimentos em disco (2022 a 2026), e 1.335 extraídos, quase todos do segundo semestre de 2026. A amostra da calibração (seção 9) é de 2024 e 2025: só 11 dos 240 casos estavam na base. As "lacunas" vistas na calibração são, em boa parte, temas que a janela extraída nunca viu. É também a melhor estimativa do que acontece ao importar histórico: cerca de 5% dos atendimentos trazem uma ação que o catálogo não tem.

**O rótulo livre não se repete, nem dentro do mesmo modelo.** Dos 500 rótulos acrescidos vigentes, 474 (95%) aparecem em um único atendimento. Duas rodadas idênticas do mesmo modelo, nos mesmos 120 atendimentos: em 9 as duas criaram rótulo novo, e só em 3 o rótulo saiu igual; em outros 12, só uma das rodadas achou que era novo. Dos 433 alias decididos com a regra "duas ou mais ocorrências", 407 vinham de um atendimento só; em 224 deles as "duas ocorrências" eram o pedido e a solução do mesmo atendimento. O critério "ação que se repete" nunca foi medido de fato.

**Os dois problemas são um só.** Quando um rótulo específico vira alias de uma ação genérica ("corrigir dados no sistema"), o módulo que estava no nome do rótulo se perde. As 19 ações sem módulo recebiam 115 dos 503 alias. Na área piloto, os 86 atendimentos cuja ação principal é uma das quatro maiores caem todos no assunto "Geral": 58% de tudo o que está em "Geral". Fundir mal é o que desfaz o tema.

**A fila de uma ocorrência é de outra natureza.** Nos alias antigos, 63% das ocorrências são o pedido do solicitante. Na fila aberta ao baixar o mínimo para uma ocorrência, só 10%: 59% são o que foi feito para resolver e 29% o que cabe a outra área. A auditoria (leitura de cada decisão contra o texto do atendimento e a definição da ação; julgamento de LLM, não gabarito humano) classificou como corretas 62% das decisões dessa fila, contra 86% numa amostra das antigas. Só 4 dos 12 descartes eram ruído: 9 das 13 ocorrências descartadas eram "isto cabe a outra área", o que a triagem usa para orientar e transferir.

**O curador decidia sem ver as definições.** Recebia de cada ação o id, o nome e o objeto. A mesma chamada repetida varia 8% a 12%; com a descrição e o "o que não é" de cada ação, 32% a 43% das decisões mudam. Os alias vão para ações mais específicas e os alias em ação genérica caem. Mas, com o critério de descarte antigo ("específico demais para se repetir"), o curador mais informado descarta quase o dobro (22 contra 12): sem o genérico para jogar, joga fora. Informação a mais só ajuda junto com a mudança do critério.

### 10.2 Embedding: medido, e de fora por enquanto

Três modelos multilíngues locais (241 MB, 1,1 GB e 2,1 GB), em CPU, sem enviar dado para fora.

| Uso | Resultado |
|---|---|
| Achar a ação de um rótulo (478 alias como gabarito) | Com o id só, o acerto na primeira posição fica entre 23% e 36% em qualquer método. Com sinônimos e a memória dos alias já decididos, entre 62% e 72%. O salto vem da memória, não do método. O modelo pequeno não ganha da comparação de palavras; o grande ganha 5 a 7 pontos. |
| Ancorar sozinho por limiar | Dentro da amostra existe limiar com 98% a 99% de precisão. Fora dela não se sustenta: em rótulos de temas novos, o melhor modelo juntaria "cancelar nota fiscal" e "dar baixa em nota fiscal" com "cancelar baixa de nota fiscal". |
| Vizinhos no catálogo | Os pares mais próximos são vizinhos legítimos, separados por quem efetiva; em 5 dos 8 primeiros, o "o que não é" de um cita o outro pelo nome. |
| Agrupar grafias da mesma lacuna | O único uso com ganho: une 6 a 8 de 8 grupos conhecidos, contra 1 da comparação de palavras. Com erros (junta "orientar exclusão" com "excluir"), então só como sugestão. |
| Tema | O campo `objeto` prevê o módulo de uma ação em 89% dos casos; o vizinho por embedding, em 32% a 43%. |
| Reduzir o catálogo no prompt | Busca por palavras traz a ação certa entre as 50 primeiras em 91% a 94%; embedding, em 78% a 87%. Com cerca de 200 ações não compensa. |

Um achado explica a tabela: o curador agrupa por **quem efetiva**, não pela redação. Rótulos que ele pôs no mesmo grupo têm semelhança de texto mediana de 0,39, contra 0,27 entre grupos diferentes. Semelhança de texto não substitui a curadoria.

### 10.3 O que a literatura diz

Duas pesquisas com verificação por busca (parte dos artigos lida na íntegra, parte por resumo; quase toda a evidência é em inglês e em bases públicas).

- O desenho mais próximo do nosso é extrair livre, pedir uma definição, recuperar poucos candidatos do esquema e deixar o modelo escolher, com a opção explícita "nenhum" (Zhang e Soh, *Extract, Define, Canonicalize*, EMNLP 2024).
- Modelos evitam responder "nenhuma das anteriores", o que explica o uso da ação genérica quando se força a ancoragem (Tam et al., 2025; Arora et al., 2024).
- Mostrar ao extrator os rótulos novos já criados reduz a proliferação (Rodriguez et al., *IntentGPT*, 2024).
- Fusão errada é o erro caro: o sistema clássico de aprendizado contínuo que nunca rebaixava o que promovia viu a precisão cair de 90% para 57% (Carlson et al., *NELL*, AAAI 2010); poucos falsos positivos contaminam grupos inteiros por transitividade (de Meer Pardo et al., *GraLMatch*, EDBT 2025). Daí: alias reversível, com proveniência, e na dúvida não fundir.
- Embedding confunde opostos (Vahtola et al., 2022): serve para recuperar candidatos, não para fundir.
- Para o tema: tratar a ação como par (verbo, objeto), com o tema no objeto, é a recomendação da norma de vocabulários controlados (ANSI/NISO Z39.19, que manda dividir "ação transitiva + objeto"); a categoria residual deve ser "parei no nível de cima", não uma classe; e a evidência de uma ação rara pode ser emprestada do nível de cima por *shrinkage* (McCallum et al., ICML 1998), com ganho justamente onde falta dado.
- A ontologia de referência da dissertação foi gerada por um algoritmo estatístico sobre palavras-chave de 16 milhões de artigos (Osborne e Motta, *Klink-2*, ISWC 2015; Salatino et al., ISWC 2018), com parte manual pequena: dois ramos revistos por especialistas, um comitê de três pessoas, e a precisão publicada medida em 88 tópicos de uma área. O que se transfere é o critério relativo de fusão (dois termos só são o mesmo se forem mais parecidos entre si do que os irmãos) e resolver sinônimos antes de contar. O núcleo estatístico não se transfere: depende de contagens grandes, e aqui 95% dos rótulos aparecem uma vez.

### 10.4 O que foi implementado

- **Curadoria em toda rodada, para todo rótulo novo.** Uma ocorrência basta. Quem decide "é novo?" é a curadoria, que vê a fila do bloco inteira, e não a leitura.
- **Quatro decisões:** alias, ação nova, **revisar** e descarte. Descarte só para o vago. O que a equipe disse caber a outra área nunca é descartado: se o curador mandar, vira revisar.
- **O curador vê** a definição, o "o que não é" e a natureza de cada ação, as ações sem módulo marcadas como genéricas (último recurso), e de cada rótulo o papel, a área e o trecho.
- **Ação nova nasce com o seu "o que não é"**, citando a vizinha pelo id. Só entra no prompt da leitura a promovida que tem esse limite.
- **Travas no código:** ação "nova" com o id ou a forma de uma existente vira alias; alias para ação inexistente vira revisar; texto digitado em teste não alimenta o catálogo; ação promovida que uma consolidação absorveu sai do catálogo.
- **Forma normalizada na âncora**, sem modelo: rótulo que só muda preposição, plural ou ordem resolve na hora (100% de precisão medida, cobertura pequena).
- **Proveniência:** o fato resolvido por alias leva a ação canônica, mas guarda o rótulo que a leitura escreveu e o desconto do acrescido. Cada decisão da curadoria fica num registro só de acréscimos.
- **Em blocos**, com os rótulos do mesmo objeto juntos e cada bloco vendo o que o anterior promoveu; contagem por atendimento.

### 10.5 Resultado da curadoria nova

Mesmos 63 rótulos, partindo do mesmo estado.

| | Curadoria antiga | Curadoria nova |
|---|---|---|
| Alias | 30 | 30 |
| Ações novas | 11 (de 22 rótulos) | 21 (de 21 rótulos) |
| Para revisar | não existia | 10 |
| Descartes | 12 | 0 |
| Alias em ação genérica | 7 | 5 |
| Custo da rodada (63 rótulos) | US$ 0,11 | US$ 0,22 a 0,43 |
| Concordância entre duas rodadas idênticas | 88% a 92% | 85% |

- Dos 24 casos que a auditoria marcou como errados ou duvidosos, 15 foram para onde ela indicou, e 3 foram para revisão citando a ação indicada.
- As 21 ações novas vieram todas com "o que não é", e todos os ids citados existem no catálogo (conferido por código).
- As 9 divergências entre as duas rodadas são entre decidir e mandar para revisão, ou entre alias e ação nova no mesmo grupo de rótulos; nenhuma entre dois alias diferentes. No catálogo ficou o consenso das duas rodadas: 26 alias, 19 ações novas e 18 rótulos para revisar.

Limites declarados: não há gabarito humano (a referência é a auditoria, também de LLM); a curadoria nova promove mais e agrupa menos, então o catálogo cresce mais rápido (10% numa rodada), e o contrapeso — a consolidação de competências, que funde e delimita — ainda é manual; a amostra de validação da extração é de 2024 e 2025 e quase não exercita as ações promovidas a partir de 2026, então o ganho do catálogo vivo na leitura ainda não foi medido.

### 10.6 Como avaliar: o gabarito que não existe

Tudo o que as seções 10.1 a 10.5 dizem sobre a qualidade da curadoria usa referências fracas, e convém dizer quais: os "alias decididos" são decisões do próprio curador (medir contra eles é medir quem o imita); a auditoria é a leitura de outro LLM (o protocolo da seção 9 proíbe LLM como juiz); a concordância entre rodadas mede estabilidade, não acerto. Para sinônimos e curadoria não há gabarito humano.

O dado tem, porém, uma verdade humana que não depende de opinião: **quem de fato resolveu cada atendimento**. Régua construída sobre ela, sem LLM: para cada atendimento concluído e acionável, prever a pessoa a partir só dos atendimentos concluídos antes da abertura dele, agrupando pela ação pedida principal depois de aplicar o mapeamento rótulo → ação em avaliação. Comparação caso a caso, na mesma amostra, com teste do sinal. É um substituto da triagem completa (sem peso por data, sem decisões da equipe, sem a cascata inteira) e serve para comparar mapeamentos entre si.

| Agrupamento | Pessoa certa na primeira indicação (1.142 atendimentos) |
|---|---|
| Sem curadoria (cada rótulo é uma ação) | 38,4% |
| Ação, com a curadoria | 47,5% |
| Só o tema (objeto) | 48,6% |
| Ação e, sem histórico, o tema | 48,9% |

- **A curadoria vale:** em 123 atendimentos só a versão com curadoria acerta, em 20 só a sem (p < 0,001).
- **Descer para o tema quando a ação não tem histórico melhora:** 32 contra 15 (p = 0,02). É o *shrinkage* da seção 10.3 medido aqui, e é o que permite ao catálogo crescer sem perder resposta: a ação nova, sem histórico, cai no tema.
- **O tema sozinho prevê tão bem quanto a ação** (68 contra 55, p = 0,28). Nesta base, a granularidade fina da ação não compra previsão de pessoa.
- **A régua não enxerga a mudança da seção 10.5:** entre a curadoria antiga e a nova a previsão muda em 3 atendimentos de 1.142. As decisões novas tocam o que foi feito e o que cabe a outra área, não o pedido principal. Não há, portanto, medição independente de que a curadoria nova é melhor que a antiga; os indícios da 10.5 são contra referência de LLM.

Três réguas, cada uma para o que a outra não vê: (1) efeito em quem resolveu, para mudanças que tocam muitos atendimentos, e que fica mais sensível com mais histórico extraído; (2) efeito em para onde o atendimento foi (transferências e recusas reais), para o que cabe a outra área; (3) um gabarito humano pequeno de pares "é a mesma ação?", feito pela equipe, que é a única medida direta de fusão correta.

### 10.7 Consolidação periódica: a proposta e o que a literatura pede

Proposta: um segundo pipeline, periódico e fora da linha, que percorre o catálogo e junta o que entrou separado. A curadoria da seção 10.4 decide rótulo a rótulo e funde pouco; a consolidação seria a que funde, com mais contexto.

**Quem gera bons candidatos**, medido contra os 472 alias decididos (com a ressalva da 10.6: o curador antigo decidia olhando o objeto, o que favorece esse sinal):

| Sinal | Ação certa entre as 10 primeiras | Ação certa na lista | Tamanho mediano da lista |
|---|---|---|---|
| As mais frequentes | 9% | – | 213 |
| Mesmas palavras | 66% | 79% | 28 |
| Mesmo objeto | 70% | 70% | 5 |
| Ações de quem resolveu o atendimento | 28% | 65% | 48 |
| Os três | 84% | 99% | 73 |

Os três sinais são complementares e dispensam modelo. "Quem resolveu" sozinho ordena mal (uma pessoa efetiva dezenas de ações) e, entre as ações do catálogo, perfis de efetivador parecidos aparecem em 511 pares, contra 267 com o mesmo objeto e 2 com os três sinais (ambos vizinhos legítimos). No catálogo já consolidado quase não há o que fundir; o trabalho de maior valor é redistribuir os 115 alias presos nas 19 ações genéricas.

**O que a literatura acrescenta** (pesquisa com verificação por busca; parte lida na íntegra, parte por resumo):

- O desenho em duas velocidades é o padrão em resolução de entidades incremental (Gruenheid, Dong e Srivastava, PVLDB 2014), em plataformas de grafo de conhecimento (Ilyas et al., *Saga*, SIGMOD 2022) e em memória de agentes (Park et al., *Generative Agents*, UIST 2023).
- **Só fundir é o pior caso.** O incremental que só funde é "the worst incremental approach in terms of quality" (Gruenheid et al.); a rodada precisa também separar e mover. O algoritmo que gerou a ontologia de referência alterna separar e fundir até não haver mudança (Osborne e Motta, ISWC 2015).
- **Comportamento é bloco e veto, não prova.** O trabalho clássico de sinonímia por contexto só compara termos com 25 ou mais ocorrências (Yates e Etzioni, JAIR 2009), e a evidência relacional piora quando a vizinhança é grande (Bhattacharya e Getoor, TKDD 2007). O análogo mais direto de "quem efetiva" vem da mineração de processos: rótulos de atividade são o mesmo se têm o mesmo contexto de fluxo e de quem executa (Sadeghianasl et al., CoopIS 2019). Com uma ocorrência por rótulo, serve para montar o bloco e para vetar.
- **Não fechar por cadeia.** Um comparador com F1 de 81,5 por pares cai a precisão 0,02 quando se contam os pares implicados por transitividade (de Meer Pardo et al., *TransClean*, 2025).
- **Decisões negativas persistentes** ("A não é B") e correções humanas como entrada da rodada seguinte, ou as rodadas se desfazem (Whang et al., VLDB Journal 2009; *Saga*).
- **Consolidar pode piorar.** Há tabela publicada em que a atualização fora da linha derruba a acurácia de 67,8 para 65,4 (Fang et al., *LightMem*). A Gene Ontology deixou de fundir termos em 2022: torna obsoleto com ponteiro de substituição.
- **Avaliar sem gabarito grande:** sortear um item e pedir ao anotador que conserte o grupo inteiro dele (Binette et al., 2024); a distância em fusões e separações entre duas rodadas (Menestrina et al., PVLDB 2010) mede a oscilação.

**Encaminhamento:** medir antes de construir. Primeiro a taxa de duplicata real (uma amostra das ações criadas pela curadoria nova, com um humano dizendo se já existia equivalente): se for baixa, o crescimento é lacuna e o pipeline não se paga. Depois o relatório de candidatos e de heterogeneidade das ações genéricas em modo sombra, sem aplicar nada; aplicação automática só no nível mais alto de evidência; separação de ação genérica sempre com humano. A régua da 10.6 é a medida do efeito.

### 10.8 O que acontece ao importar histórico (24/12/2026)

Com o extrator barato aprovado (seção 9) e a curadoria nova (10.4), o histórico da área piloto que já estava coletado foi extraído em fatias, da mais recente para a mais antiga, com curadoria entre elas. Primeira fatia: os 2.158 atendimentos concluídos de janeiro de 2025 a junho de 2026.

| Medida | Resultado |
|---|---|
| Custo da leitura | US$ 1,71 (US$ 0,0008 por atendimento) |
| Ações pedidas ancoradas direto no catálogo | 92% |
| Rótulos novos para a curadoria | 173 (8 a cada 100 atendimentos) |
| Decisão da curadoria | 5 alias, 106 ações novas (de 145 rótulos), 23 para revisar, nenhum descarte; US$ 1,41 |
| Ações novas com um único atendimento de apoio | 84 de 106 |
| Objetos das ações novas que o catálogo não tinha | 46 de 79 |

- **O catálogo cresceu quase 50% numa rodada** (de 217 para 323 ações). O crescimento parece legítimo: os temas são de um período que a base nunca tinha visto, nenhuma ação nova tem nome próximo de uma existente, nenhum par de novas se parece entre si, e todas nasceram com o seu "o que não é". Mas ninguém as conferiu, e a maior parte tem um caso só.
- **O tema se organizou sozinho pelo objeto.** As ações novas de uma mesma obrigação fiscal caíram todas sob o mesmo objeto, e a taxonomia encaixou 39 objetos novos nos assuntos existentes e abriu dois assuntos novos.
- **O prompt da leitura carrega o catálogo inteiro**, e ficou 50% maior. A segunda fatia, lida com ele, andou a menos da metade do ritmo da primeira.

**Segunda fatia: os 2.420 concluídos de 2022 a 2024.** Leitura por US$ 2,07, com 93% das ações pedidas ancoradas direto; 162 rótulos novos, que a curadoria resolveu em 9 alias, 104 ações novas, 19 para revisar e 1 descarte (US$ 1,64). Dois fatos, no mesmo dado:

- **O catálogo vivo trabalhou:** as ações promovidas na primeira fatia foram usadas 341 vezes na segunda.
- **A taxa de novidade quase não caiu** (de 8 para 6,7 rótulos a cada 100 atendimentos). Em dois dias o catálogo foi de 217 para 427 ações, e o texto do catálogo no prompt da leitura quase dobrou (de 84 mil para 164 mil caracteres).

Das 229 ações promovidas, 146 têm um único atendimento de apoio. As 83 que têm dois ou mais concentram 74% dos atendimentos que usam ação promovida; pôr só essas no prompt reduziria o aumento de 94% para 33%. Era a regra candidata: a ação nova existe e junta evidência desde a primeira ocorrência, mas só vai ao prompt da leitura com dois atendimentos ou com a confirmação da equipe. Testada antes de entrar, não passou (seção 10.9).

O histórico inteiro da área (4.578 atendimentos de cinco anos) custou US$ 3,78 de leitura, US$ 3,05 de curadoria e US$ 0,19 de taxonomia.

**Mais histórico não melhora a indicação de quem resolve.** Pela régua da seção 10.6, nos 477 atendimentos abertos nos últimos quatro meses, usar só a evidência dos seis meses anteriores ou todo o histórico dá 54,1% contra 55,3% de pessoa certa (24 contra 18 casos, sem significância). Na triagem completa, com o grafo duas vezes e meia maior, os 150 atendimentos mais recentes dão 55 acertos de pessoa (eram 56) e 98 de 121 no grupo de retirada (eram 97). Quem resolve muda com o tempo, e o recente basta. O histórico serve ao catálogo. Com os cinco anos carregados, a triagem completa dá 53 acertos e 95 de 119 no grupo: três casos a menos, dois deles atendimentos que a triagem passou a mandar para outra área. Na régua, sem peso por data, o histórico longo ajuda o agrupamento pela ação (54,3% contra 49,7%, p = 0,01) e atrapalha o agrupamento por assunto (51,2% contra 54,1%, p = 0,10): quem resolvia anos atrás polui o assunto, e o peso por data da triagem segura quase todo esse efeito. Consequência para o custo de abrir uma área nova: uns seis meses de histórico são suficientes para a indicação.

**A cascata da triagem já é o melhor agrupamento medido.** Na mesma régua, assunto × unidade de quem pede → assunto × tipo → assunto → unidade acerta mais que a ação, que o objeto e que qualquer combinação com a ação ou o objeto na frente. A sugestão da seção 10.6 de descer da ação para o tema vale contra a ação sozinha, não contra a cascata em uso.

**Custo para a organização inteira, com o extrator novo.** Pela numeração, que é sequencial, são 12 a 13 mil atendimentos por mês. A US$ 0,001 de leitura e US$ 0,0005 de curadoria por atendimento, mais US$ 2 a 3 fixos por área (cerca de 70 áreas): os últimos seis meses saem por cerca de US$ 300, contra US$ 1.100 da estimativa da seção 8; tudo desde 2022 (687 mil), por cerca de US$ 1.200. Três condições: acesso de leitura às outras áreas; catálogo por área no prompt (com o catálogo inteiro o custo por atendimento cresce com o número de áreas); e, no volume inteiro, processamento em lote pela API em vez da assinatura.

**A revisão pela equipe virou parte do sistema.** As perguntas sem gabarito (o que o curador mandou revisar, as ações que promoveu, os pedidos presos em ação genérica) aparecem numa tela para quem conhece a área. As respostas ficam num registro só de acréscimos, entram por cima da curadoria em toda leitura, podem ser desfeitas, e o "não é esta" vira decisão negativa permanente. É o gabarito humano pequeno da seção 10.6 sendo construído no uso.

**Cada pergunta vai para quem trabalha com ela.** Uma fila única de 401 perguntas não tem dono. O dado estruturado já diz quem concluiu cada atendimento, então a pergunta herda os responsáveis dos atendimentos de onde saiu: quem os concluiu e continua ativo, pelo mesmo critério de atividade da triagem. Para o item que só tem histórico antigo, vale quem mais conclui hoje o assunto dele. Isso cobre 385 das 401 perguntas (370 pela conclusão, 15 pelo assunto), distribuídas por 14 pessoas de forma muito desigual (de 1 a 138): a revisão pesa em quem mais resolve, que é também quem mais sabe. A tela filtra por pessoa e o endereço leva o filtro, para cada um receber o link do que é seu; é filtro, não trava. Nenhum LLM entra nessa atribuição.

### 10.9 A regra candidata do prompt: testada e descartada (24/12/2026)

A regra parecia segura pelos números da seção anterior. O que a derrubou foi olhar de onde vinham os "dois ou mais": das 83 ações promovidas com dois atendimentos ou mais, 40 tinham um só quando entraram no prompt, e chegaram a dois porque a leitura seguinte as escolheu direto no catálogo (139 escolhas). Com a regra, elas não estariam lá para serem escolhidas. A contagem que justificava a regra era produto do mecanismo que a regra desligaria.

**O teste.** A importação em fatias deixou um experimento natural. Para os 217 atendimentos da segunda fatia em que a leitura tinha escolhido uma ação promovida, o estado do catálogo antes dela é conhecido: 125 promovidas no prompt, das quais a regra manteria 27. Os 217 foram relidos com o mesmo extrator em três prompts: o da época (controle), o da regra, e um intermediário em que a ação com um atendimento só aparece em linha curta (id, nome e objeto, sem definição nem limite). As 96 escolhas de ações que a regra manteria servem de controle interno; a releitura com o prompt da época mede o quanto a leitura varia sozinha.

| Os 126 pedidos de ações com um atendimento só | Prompt da época | Só com 2+ | Linha curta |
|---|---|---|---|
| ancoraram de novo na ação | 99 | 0 | 89 |
| caíram em outra ação do catálogo | 15 | 70 | 20 |
| saíram como rótulo livre, para a curadoria | 5 | 43 | 6 |
| sumiram da leitura | 7 | 13 | 11 |
| Atendimentos com ação pedida principal genérica (de 217) | 12 | 33 | 10 |
| Controle: as 96 escolhas de ações mantidas, ancoradas de novo | 80 | 82 | 83 |
| Custo da leitura dos 217 | US$ 0,195 | US$ 0,178 | US$ 0,197 |

- **A ação fora do prompt não continua juntando evidência.** A hipótese era que o pedido sairia como rótulo livre e a curadoria o juntaria à ação. Só um terço sai assim. Mais da metade é absorvida por outra ação do catálogo, quase sempre uma genérica, sem deixar rastro na fila da curadoria. Um extrator instruído a preferir o catálogo (seção 9) prefere uma ação vizinha a declarar lacuna.
- **A economia é pequena.** Um quarto a menos de prompt deu 9% a menos de custo: o catálogo é o trecho que fica em cache entre as chamadas. O mesmo já se via entre as duas fatias (prompt cerca de 50% maior, custo por atendimento 8% maior).
- **A linha curta não é meio-termo.** Não economiza, e tende a ancorar menos (18 perdidos contra 8 ganhos, p = 0,08).

O prompt segue com todas as ações promovidas que têm limite declarado. O crescimento do catálogo fica por conta da revisão da equipe, que funde duplicatas, e do catálogo por área no prompt, que já era condição para abrir outras áreas.

**Duas lições de método.** Um número que resume o uso de um mecanismo ("as que se repetem concentram 74% do uso") não diz o que acontece sem ele; o contrafactual tem de ser relido, e a importação em fatias dá esse estado anterior de graça. E os braços de um experimento precisam de arquivos próprios: as duas primeiras releituras rodaram em paralelo e gravavam o prompt no mesmo arquivo de trabalho, de modo que o controle leu com o prompt do outro braço. O tamanho do arquivo denunciou; o controle foi refeito isolado. O defeito não era só do experimento: duas triagens simultâneas regravavam o mesmo arquivo de prompt. O arquivo passou a levar o hash do conteúdo no nome, com gravação atômica.


### 10.10 Um agente por etapa, o mesmo protocolo e um revisor (24/12/2026)

Depois de calibrar só a leitura em massa, as outras etapas com LLM (leitura de um pedido na tela, roteador, curador) e o resultado final sem LLM (quem resolve) foram testadas em paralelo, cada uma por um agente próprio. O risco de dividir assim é cada agente medir do seu jeito e o conjunto ficar incomparável. Daí um protocolo único, escrito antes:

- amostras de afinação e de validação separadas pelo hash do número do atendimento; o agente só vê a de afinação, e a validação é rodada por quem orquestra, com o harness que o agente entrega;
- o controle é a configuração em uso, relida no mesmo dia, duas vezes: a discordância entre as duas é o piso de ruído;
- três medidas para todos (qualidade com ouro estruturado e sem LLM julgando, custo, tempo), comparação pareada com teste do sinal, e uma regra de decisão só: troca por mais barato se custar até 70% e não piorar além da margem; troca por melhor se ganhar com p < 0,05 nas duas amostras; empate fica como está;
- toda variante de prompt testada num candidato roda também no modelo de controle;
- toda execução é reportada, e cada relatório tem uma seção obrigatória de ameaças à validade;
- cada agente escreve só na própria pasta, não edita o repositório, e o grafo é só para leitura.

No fim, um quinto agente, revisor, recebe os planos, os harness e os dados (não as conclusões) com a tarefa de procurar o que não se sustenta: refaz as contas, confere a divisão das amostras, e audita também as decisões de quem orquestrou.

| Etapa | Resultado na afinação | Na validação | Decisão |
|---|---|---|---|
| Quem resolve: composição do grupo de retirada | 223 → 231 de 282 (só o atual 2, só o novo 10; p = 0,039) | 225 → 225 de 261 (5 × 5) | não aplicado |
| Leitura da tela: Haiku esforço baixo no lugar do Sonnet | pessoa certa 41 × 41 de 80; 5% do custo | só o Sonnet 1, só o Haiku 4, de 80; rota igual em 59 de 60 | em aberto (ver abaixo) |
| Roteador: Haiku no lugar do Sonnet | 43,3% × 45,0% de rota certa; trivial 40,0% | não rodada | inconclusivo |
| Curador: Haiku e Opus no lugar do Sonnet | Haiku 63,3% × 70,0%; Opus 70,0% por 1,94 vez o custo | Haiku 73,3% × 76,7% | fica o Sonnet |

O que essa rodada ensinou, mais do que os modelos:

- **A validação separada pagou-se na primeira decisão.** A mudança na composição do grupo tinha p = 0,039 na afinação e desapareceu na validação. O agente tinha avisado que eram três configurações testadas; sem a segunda amostra, teria virado mudança no sistema.
- **O mesmo sistema dá 44% numa metade da população e 49% na outra** (79% e 86% no grupo). Diferenças de poucos pontos entre rodadas, que vinham sendo relatadas como evolução, eram ruído.
- **Três réguas ficaram perto do trivial.** O roteador acerta a rota em 45% e "sempre a mesma área e o mesmo assunto" acerta 40%; na área sozinha, perde para a resposta fixa, porque a base só tem atendimentos que passaram por uma área. O grupo de seis não se distingue dos seis que mais concluíram. A leitura acrescenta poucos acertos a "só a unidade de quem pede". Isso virou regra no meio do caminho: toda régua declara o seu trivial, e régua que não o vence não decide troca. O acerto de 98% do roteador, relatado antes, era desse tipo: manter sempre a fila de entrada faria 99%.
- **Uma etapa sem gabarito ganhou régua objetiva.** Para o curador, o truque do experimento da seção 10.9 foi generalizado: esconde-se uma ação da leitura e o pedido que ancoraria nela sai como rótulo livre, cuja ação certa é conhecida. Metade dos rótulos é apresentada com a ação no catálogo (a resposta certa é juntar) e metade com ela tirada (a resposta certa é não juntar), para que "juntar tudo" e "criar tudo" façam 50%. Nessa régua o modelo barato mostra um viés de direção clara: junta o que é novo ao que já existe.
- **O teto importa mais que o modelo.** Na indicação da pessoa, do modelo mais barato ao mais caro o acerto fica entre 40 e 43 de 80, e entrar com o assunto "verdadeiro" muda 3 casos para pior e 4 para melhor. Vários analistas concluem o mesmo assunto: quem mais conclui um assunto faz 43% dos casos dele. Perseguir esse número com leitura melhor era um caminho que não se sustentava.

**O que o revisor derrubou.** O revisor confirmou as contas e as divisões, e achou erros de quem orquestrava:

- A troca da leitura tinha sido anunciada como "passou em tudo o que foi registrado antes". Faltava uma secundária do próprio plano: o modelo barato deixa mais pedidos numa ação genérica, sem módulo (20,7% contra 13,9%; só um acerta × só o outro, 2 × 21 em 280 pares, p = 0,0001). A métrica principal não vê isso porque a indicação se apoia na unidade de quem pede. A troca deixou de ser tratada como neutra e foi levada a quem opera, com uma terceira saída a medir: ler com o barato e reler com o caro só quando a ação principal sai genérica.
- A regra do trivial, escrita depois de ver resultados, tinha sido aplicada com três convenções: juntando as duas amostras numa etapa só, com triviais diferentes, e com a margem tirada do ruído de uma amostra numa etapa e da outra noutra. Uma das decisões ("fica o modelo atual no curador") saiu da convenção, não da medição. O protocolo ganhou um segundo adendo: o plano fixa antes o trivial, a amostra de onde sai o piso e se as amostras são juntadas; a comparação que vale é candidato contra trivial; as secundárias entram na decisão; e validação já vista não valida candidato novo.
- Dois vazamentos apontados pelos agentes (campos da entrada que já seriam a resposta) existiam no código, mas com efeito de 0,4% e 0,7%: não explicavam os números antigos, e não era o caso de refazer medições.
- Uma afirmação da seção 10.6 caiu: "a curadoria vale 9 pontos na pessoa certa" só vale contra o recuo para a fila inteira. Com a unidade de quem pede como recuo, que é o que a triagem usa, a diferença some (só uma acerta × só a outra: 51 × 51). O valor da curadoria é o catálogo.

Custo da rodada: cerca de US$ 18 a preço de tabela, sem nenhuma mudança de comportamento aplicada. O que ela produziu foi a lista do que parar (troca de modelo onde a etapa pesa centavos ou onde não há régua), a lista do que medir (grupo de três, um preditor fora das células, a leitura em dois passos) e várias correções no que se afirmava antes.


**Segunda rodada, no mesmo dia.** Duas etapas voltaram à fila, com atendimentos que a primeira rodada não tinha usado.

- *Leitura em dois passos* (o modelo barato lê; o caro relê só quando a ação principal sai genérica): conserta a genérica (11 em 80, contra 17 do barato sozinho e 13 do caro) sem mudar a pessoa indicada. Mas na tela custa 4,4 vezes o barato, faz um pedido em cada quatro esperar o dobro, e com poucos pedidos por hora a economia sobre o caro desaparece, porque o cache do prompt esfria entre as releituras. Ficou como decisão de quem opera.
- *Quem resolve.* Um candidato que soma os níveis da cascata com os atendimentos de abertura parecida deu, na pessoa indicada, 6 × 16 numa amostra nova e 5 × 9 na outra. Quem orquestrava escreveu, depois de ver a primeira, o critério "as duas juntas com p < 0,05", e anunciou o candidato como melhoria. O revisor mostrou que esse teste passa por acaso em 21% das vezes, não em 5%: era o mesmo erro que ele tinha apontado na rodada anterior, agora na decisão. O registro correto é "plausível, não confirmado". Ele mostrou também que 6 dos 14 acertos líquidos vinham de o solicitante escrever na abertura o nome de quem atende (sinal legítimo, que uma regra explícita aproveitaria de forma legível), e que a versão medida contornava regras do sistema (punha no grupo quem tinha parado, ignorava decisões da equipe). Nada foi implementado.
- *O que entrou no sistema* foi uma regra de operação, não uma melhoria: quem não conclui nada na fila há 180 dias não entra no grupo de retirada. Antes do commit, a versão do código foi comparada item a item com a versão medida (zero diferenças em 192), e essa conferência pegou um defeito de implementação que os testes unitários não veriam.
- *A régua do grupo* caiu de novo: nos atendimentos que a triagem resolve sem encaminhar, uma pessoa só conclui mais de 90%, e "os três que mais concluíram" ganha do sistema. É onde está a folga, e é uma pergunta diferente da que vinha sendo feita: antes de escolher o analista, saber se o atendimento vai para um analista.

O protocolo ganhou um terceiro adendo: o teste que decide usa só itens que ninguém viu quando o critério foi escrito; o critério de validação é escrito antes da afinação, com o poder esperado; candidato que repete o sentido sem passar volta à fila como "plausível, não confirmado"; e mede-se a forma que vai ser aplicada, não a do harness.

A lição desta rodada é sobre quem orquestra: separar amostras protege contra o agente que escolhe o melhor de vários, mas não protege contra o orquestrador que escreve o critério depois de ver parte do dado. O revisor independente foi o único controle que pegou isso, nas duas vezes.


**Terceira rodada: a primeira melhora confirmada.** Com o protocolo corrigido, o plano da etapa fixou, antes de qualquer item novo ser lido, a métrica (a pessoa indicada em primeiro, onde o sistema vence o trivial), o critério (p < 0,05 na afinação e na validação, cada amostra sozinha) e o tamanho das amostras pelo poder. O período pedido dava poder de 0,40; o agente estendeu a população para um ano e declarou o desvio no plano, antes de rodar. Foram 723 atendimentos na afinação e 733 na validação, que o ciclo nunca tinha usado; a exploração ficou restrita às amostras já vistas.

| Regra, sem LLM | Afinação (só a cascata acerta × só a regra) | Validação |
|---|---|---|
| A abertura cita, no começo, o primeiro nome de alguém ativo na fila: essa pessoa é a indicada | 7 × 24 (p = 0,003) | 4 × 22 (p = 0,0005) |
| A maioria dos atendimentos de abertura parecida foi resolvida na própria triagem: indica quem faz a triagem | 12 × 39 (p = 0,0002) | 12 × 31 (p = 0,005) |

As duas vieram de achados do revisor na rodada anterior, não de uma busca: o nome na abertura era o atalho que explicava parte do ganho do candidato reprovado, e os atendimentos resolvidos na triagem eram o estrato em que a régua do grupo falhava.

O revisor tentou derrubar as duas e não conseguiu, mas separou os casos. A regra do nome é estável nos dois semestres e nos dois estratos, e sobrevive sem as saudações a quem faz a triagem; entrou no sistema. A outra passou pelo critério, mas o efeito de hoje é cerca da metade do validado: a fatia de atendimentos resolvidos sem encaminhar caiu de 63% para 32% ao longo do período, e o ganho caiu junto; "quem faz a triagem" foi uma pessoa só, e nos meses em que outra cobriu a regra acertou 37% em vez de 70%. Ficou de fora até a equipe declarar quem faz a triagem. Passar no teste não bastou para aplicar: a validação responde "o efeito existiu no período", e a pergunta de quem opera é "o efeito existe hoje".

Antes do commit, a regra implementada no código foi comparada item a item com a forma medida pelo harness: zero diferenças em 1.456 atendimentos. As guardas que os dados nunca exercitaram (decisão da equipe, removidos, homônimos) ganharam teste unitário cada uma.

**Balanço das três rodadas.** Cerca de US$ 25 de chamadas de LLM a preço de tabela, mais o uso dos agentes. Duas mudanças de comportamento: uma regra de operação e uma melhora confirmada (pessoa certa de 46,7% para 49,1% na validação; 51,4% com a segunda regra, se entrar). Nenhuma troca de modelo aplicada: onde havia régua, o modelo barato igualava ou tinha um viés identificável; onde não havia, a rodada serviu para mostrar que não havia. O que mais rendeu não foi testar modelos, foi descobrir o que as réguas mediam: três delas não venciam uma resposta fixa, e cinco números que vinham sendo citados deixaram de valer.

### 10.11 Quarta rodada: aplicar o que passou e explicar cada decisão (25/12/2026)

As três rodadas tinham deixado duas decisões com quem opera: o modelo da leitura de um pedido na tela, e se a segunda regra ("resolve na triagem") entrava. As duas foram tomadas, e a rodada tratou de aplicá-las pelo mesmo protocolo. Entraram também uma ideia nova, medida e descartada, e uma funcionalidade pedida por quem usa: ver como cada triagem foi decidida.

**A troca de modelo, validada antes de entrar.** A leitura da tela passou do modelo caro para o barato. Antes de mudar a configuração, a escolha foi conferida na amostra de validação guardada desde a segunda rodada (80 atendimentos que ninguém tinha lido), um pedido por chamada, com cinco condições escritas antes de rodar: custo até 70% do atual, pessoa certa no máximo 2 itens abaixo, grupo sem perda significativa, no máximo 10 ações genéricas a mais, no máximo 2 falhas.

| | Modelo caro | Modelo barato | Pareado |
|---|---|---|---|
| Pessoa certa em primeiro | 40 | 38 | 4 × 2, p = 0,69 |
| Quem concluiu no grupo | 73 | 71 | 2 × 0 |
| Ação principal genérica | 14 | 16 | 4 × 6 |
| Custo por pedido (US$) | 0,033 | 0,0023 | 7% |
| Tempo por pedido | 7,4 s | 7,7 s | |

Passou nas cinco, a da pessoa no limite. O revisor refez a conta do que essa conferência consegue ver: com 80 itens, um modelo 3 pontos pior na pessoa passaria em metade das vezes. Ela garante que não há surpresa grande, não que os dois são iguais; a evidência mais forte são as quatro amostras da etapa juntas (320 itens: 8 × 12 na pessoa, entre −1,5 e +4,0 pontos). Nessas quatro, as duas leituras vencem "sem leitura" (22 × 44 e 15 × 41): a leitura vale cerca de 7 pontos na pessoa certa e o modelo barato os mantém. Onde ele perde é no que a tela mostra e no que entra no catálogo (mais pedidos em ação genérica). A decisão foi de custo, e o registro diz isso. O revisor corrigiu também uma frase do commit: os 80 atendimentos não eram "nunca lidos", tinham sido lidos por outro braço na véspera; o que nunca tinha sido feito era comparar as duas leituras neles.

**Uma ideia de quem usa, descartada cedo demais, e depois aprovada cedo demais.** A regra do nome casa o primeiro nome exato. A sugestão foi usar busca tolerante (erro de digitação, apelido, grafia parecida) para achar o nome quando ele vem escrito de outro jeito. A primeira exploração, só nos 1.456 atendimentos já vistos, deu zero casos verdadeiros e dezenas de casamentos com outras palavras, e a ideia foi registrada como descartada. Quem usa respondeu que nem todo falso é inútil, que dava para melhorar o casamento, e que as coisas não deviam ser descartadas com tanta facilidade. Tinha razão em dois pontos de método: tinha sido medida uma forma só (erro de letra) com um critério só (a pessoa achada concluiu o atendimento), e nada tinha sido tentado para melhorá-la.

A segunda passada, ainda só no dado já visto, abriu a pergunta: que outro nome o atendimento traz? Foram oito formas (a saudação depois da linha de assunto, os cabeçalhos de mensagem encadeada, "falei com Fulana", a forma tolerante presa ao vocativo, quem abriu o atendimento) em três usos (trocar a pessoa indicada, só entrar no grupo, só onde a regra exata não dispara), contando também quem participou sem concluir. O resultado teve três camadas:

- a forma tolerante, presa ao vocativo, parou de errar (0 casamentos falsos, contra 22) e continuou sem achar nada: nestes dados ninguém escreve o nome de alguém da equipe de outro jeito;
- **quem abriu o atendimento é da própria equipe** parecia o melhor sinal (4 × 14), mas, separado por período, invertia: num semestre a pessoa concluía 72 de 81 do que abria; no seguinte, 1 de 13, porque passou a abrir para outro resolver;
- em vez de descartar o sinal instável, ele foi **condicionado ao próprio histórico**: só vale quando, nos 180 dias anteriores, a pessoa concluiu a maioria do que ela mesma abriu. Ficou 0 × 8 no dado visto, sem nenhum disparo no período em que a prática mudou.

A regra foi medida em 3.069 atendimentos antigos que a etapa não tinha usado: na pessoa indicada, só a regra acerta em 10 e só o sistema em nenhum (p = 0,002), sem perda nas secundárias; 90 disparos, 86% de acerto. Chegou a ser ligada no código. **Não ficou.** Um segundo revisor refez as contas, não achou vazamento nem erro, e barrou pela leitura delas:

- **a régua não media onde a regra roda.** O teste decide na abertura de cada atendimento; a regra só existe na triagem em lote dos que continuam abertos. De 163 disparos, 143 eram atendimentos abertos e concluídos no mesmo dia, que nenhum lote chega a ver. Nos 20 que ficaram abertos um dia ou mais, quem abriu concluiu 35%, e o pareado é 0 × 2;
- **eram duas pessoas num episódio só.** Por item p = 0,002; por pessoa, 0,5. A amostra já vista tinha as mesmas duas, então não era réplica;
- **o critério veio depois de uma olhada.** A precisão na população nova tinha sido vista num script descritivo antes de o critério ser escrito. Sem ajuste depois, mas o teste deixou de ser cego, e a decisão de rodá-lo dependeu do que se viu;
- duas explicações escritas junto com o resultado ("a regra se desliga sozinha quando a prática muda"; "sem o histórico o sinal não serve") não tinham sido observadas.

Ficou como plausível e não confirmada, com o código atrás de uma chave desligada, para ser medida só em atendimentos abertos há um dia ou mais. O efeito de hoje seria nulo de qualquer jeito: nenhum atendimento em aberto foi aberto por quem conclui na fila.

O revisor independente acrescentou uma terceira passada, e com ela a correção mais incômoda da rodada: a conclusão "não há nome escrito de outro jeito" era falsa. As formas tolerantes tinham sido aplicadas só ao **primeiro** nome. Uma pessoa de nome composto é chamada pelo segundo nome em cerca de 100 aberturas, metade delas com a grafia comum, uma letra a menos que a do cadastro: exatamente o caso que a busca tolerante resolve, e que a ideia original previa. O dado para ver isso já estava num arquivo da primeira exploração, fora do relatório. Medido: reconhecer esse nome e trocar a pessoa indicada não ganha (7 × 9, porque a cascata já indica essa pessoa na maioria desses casos); colocá-la no grupo sem trocar a indicada dá 0 × 5. Ficou na fila, a validar. A ideia de quem usa estava certa sobre o dado; o erro foi de quem a testou.

**A segunda regra, com as condições de quem revisou.** "Resolve na triagem" tinha passado no teste e ficado de fora porque dependia de saber quem faz a triagem. Entrou assim:

- quem faz a triagem é **declarado pela equipe**, com data, num registro só de acréscimos; a tela sugere um nome pelo histórico, sem decidir por ele; sem declaração, a regra reconhece o pedido, avisa e não troca a indicação;
- a regra **não troca uma indicação já corroborada** (o estado mais forte): nos dados medidos, das 15 trocas desse tipo, 8 estavam certas antes e 5 depois;
- atendimento cuja linha do tempo ainda não foi coletada **não conta no voto**, e a tela avisa quando a linha do tempo fica atrás do grafo;
- a decisão é mostrada como "resolver na triagem", não como encaminhamento.

Antes do commit, o código aplicado foi comparado item a item com as formas medidas: a regra do nome não mudou em nenhum dos 1.456 atendimentos, e a forma conjunta só difere nos 15 itens em que a guarda nova segura a indicação corroborada, onde é igual ao controle. O que a produção tem e a medição não teve fica escrito: a pessoa declarada quando não é a do histórico, as guardas novas (achadas e conferidas na mesma amostra) e o pedido novo, em que todo o histórico vota. Hoje o efeito é zero, até a equipe declarar; com a pessoa do histórico, a estimativa é de 1 a 2,5 pontos na pessoa certa, não os 2,6 da validação.

O revisor achou dois defeitos nesta implementação antes da publicação: o registro da declaração, lido sem tolerância, derrubaria a tela com uma linha gravada pela metade; e o vizinho sem linha do tempo, que a documentação dizia ficar fora do voto, entrava contando contra. Nenhum teste da medição os exercitava. Achou ainda, de lado, que a pessoa indicada podia estar fora do próprio grupo de retirada (inativa na área, às vezes no estado mais forte): corrigido, com 2 acertos a mais em 5 casos.

**A árvore de decisão: como aquilo foi decidido.** Quem usa a tela pediu para ver a explicação de cada triagem, inclusive a consulta usada. A triagem passou a devolver, junto com a indicação, os passos na ordem em que decidiu: a leitura, a escolha da área (o modelo, a regra da equipe, a checagem dos fatos-chave, as recusas), a classificação, as ações pedidas, a decisão da equipe, a equipe ativa, cada nível da cascata (se decidiu, se só completou o grupo, se não tinha casos, se nem foi consultado), o estado com a conta que o definiu, as regras sobre o texto e o grupo de retirada. Cada passo traz a pergunta, a resposta, os números que pesaram, o método e as consultas ao grafo que de fato rodaram ali, com o Cypher, os parâmetros, o número de linhas e o tempo.

Três escolhas de desenho valem fora deste caso:

- **A explicação é o registro da execução, não um texto escrito depois.** As consultas são gravadas pelo próprio cliente do grafo enquanto a decisão roda, dentro de um bloco aberto por quem pede; cada passo leva as consultas feitas desde o passo anterior. Não há como a explicação mostrar uma consulta que não rodou.
- **Quem não pede não paga.** Sem o bloco, nada é gravado e o resultado é o mesmo; a triagem em lote e os testes de regressão não mudam. A conferência item a item contra a forma medida continuou dando zero diferenças com a explicação no código.
- **Os passos que não decidiram também aparecem.** "Não se aplica", "não foi consultado" e "disparou, mas uma guarda não deixou trocar" são respostas. É o que permite a quem conhece a área discordar do passo certo.

A primeira versão da árvore tinha cinco passos que afirmavam o que o código não tinha feito ("nenhum nome citado" quando o nome estava lá e uma guarda o barrou; "a checagem mudou a área" quando a área não mudou). O revisor achou lendo cada texto contra a lógica; a correção foi fazer o código devolver o motivo, em vez de o texto supor. Uma explicação que registra a execução ainda pode mentir no rótulo.

A árvore não muda nenhuma decisão. O que ela muda é quem consegue auditar: a regra que antes só aparecia como "resolveu 23 de 42" agora mostra de qual nível veio, por que não foi o nível acima, e a consulta para repetir a conta.


### 10.12 A explicação aponta o defeito: o caso sem histórico (25/12/2026)

No mesmo dia em que a árvore de decisão foi publicada, quem usa a tela triou um pedido de exemplo e perguntou por que ele tinha ido para a pessoa indicada. A árvore respondeu, e a resposta era um defeito: o assunto tinha caído em "Geral" (o módulo da ação pedida pertence à taxonomia de outra área), o pedido não trazia a unidade de quem pede, nenhum nível da cascata se aplicava, e a indicação vinha do cadastro de tratantes do sistema de origem, em ordem alfabética. Na própria árvore, o passo das ações pedidas dizia que outra pessoa tinha efetivado aquela ação 19 vezes.

**O tamanho do problema.** Nos 1.456 atendimentos já usados nas rodadas anteriores, esse caminho decide 83 (5,7%), quase todos sem unidade, e acerta a pessoa em 3. Quem concluiu de fato só está no grupo de retirada em 20. Era o caminho mais fraco do sistema e nenhuma régua o tinha isolado, porque ele se dilui nos outros 94%.

**A ideia óbvia, medida antes de construir.** O exemplo sugeria usar "quem efetivou a ação pedida" como recuo. Medido no dado já visto: acerta 7 de 83 nesse estrato, e usado antes dos outros níveis piora (50 × 17 e 100 × 52). As ações que caem ali são quase todas genéricas, e quem mais as efetivou é sempre a mesma pessoa. O exemplo era a exceção.

**O que foi validado.** Duas formas simples iam bem no dado visto: "quem mais concluiu na área em 60 dias" (o trivial que a cascata vence em todo o resto) e "quem concluiu os atendimentos de abertura mais parecida e, sem parecido, quem mais concluiu". O plano fixou a primeira como candidata e a segunda como referência, com população nova (24 meses que o ciclo nunca tinha usado) e critério escrito antes. Só os atendimentos que podem ficar sem nível (sem unidade, ou com unidade nunca vista) precisaram de leitura: 324 de 1.631, por US$ 0,26.

| Estrato sem histórico (39 atendimentos em cada amostra) | Afinação | Validação |
|---|---|---|
| Candidata: quem mais concluiu em 60 dias | 3 × 10, p = 0,09 | 2 × 7 (só descrição) |
| Referência: parecidos e, sem parecido, quem mais concluiu | 1 × 17, p = 0,0001 | **1 × 12, p = 0,003** |

A candidata não passou na afinação. A referência foi levada à validação com o desvio escrito antes de a amostra de validação ser aberta. O revisor independente examinou esse ponto e calculou a chance de o procedimento aprovar por acaso (3% no pior caso): o teste vale, e o registro é "confirmado com ressalva". O que está confirmado é que a regra vence o cadastro. Não está confirmado que olhar os parecidos renda mais que mandar direto a quem mais conclui: no período recente as duas formas empatam.

**"Com mais dados seria melhor?"** A pergunta veio de quem usa, e três medidas baratas a responderam. (1) Mais meses de histórico não mudam nada: com o índice dos parecidos limitado a 3, 6, 12 ou 24 meses, ou inteiro, o acerto no estrato é o mesmo (55%). (2) O que pesa é o pedido ser recorrente: sem nenhum parecido, 39%; com 15 parecidos, 70%. (3) O dado que falta é um campo, não volume: a unidade de quem pede. Para saber quanto ela vale sem coletar nada, o campo foi escondido nos atendimentos que o têm: a pessoa certa cai de 52,2% para 38,7% com o código antigo e para 48,0% com a regra nova, que recupera 70% da perda. Tentar adivinhar a unidade pelo texto, pela assinatura ou pelo endereço citado piora o resultado. E a medição mostrou que o campo coletado é o do cadastro atual da pessoa, não o do momento da abertura.

**A regra de quem usa.** A resposta de quem usa a "sempre vai faltar algo quando o tema é novo" foi uma decisão de operação: cada área tem uma pessoa responsável por triar os temas novos. Ela entrou na ordem (parecidos, pessoa declarada, quem mais concluiu, cadastro) como declaração da equipe, não como melhoria medida, e o registro diz isso: sem declaração, o sistema se comporta como foi medido, conferido item a item.

Três coisas valem fora deste caso:

- **A explicação serve a quem melhora o sistema, não só a quem o usa.** O defeito apareceu no primeiro dia de uso da árvore de decisão, por uma pergunta de quem conhece a operação, num caminho que as réguas agregadas não mostravam.
- **O trivial que perde em geral pode ser o melhor recuo.** "Os mais ativos" perde para a cascata onde ela tem evidência (12% a 40% de acerto) e acerta mais da metade onde ela não tem nenhuma.
- **Esconder um campo mede o valor de coletá-lo.** Antes de pedir um dado novo ao sistema de origem, dá para saber quanto ele vale tirando-o de onde ele já existe.

### 10.13 A ingestão sai da máquina de quem desenvolve (26/12/2026)

A base publicada era uma cópia da base da máquina de desenvolvimento, e ficava parada entre uma cópia e outra: a triagem no ar não aprendia com os atendimentos novos. A ingestão incremental, que já existia como pipeline, passou a rodar dentro do próprio serviço, uma vez por dia.

**O que destravou.** A coleta dependia do login de uma pessoa no sistema de origem. O sistema de origem tem também uma interface de integração, só de leitura, liberada por endereço para os servidores da equipe, que o servidor alcança e a máquina de desenvolvimento não. O cliente de coleta ganhou um modo que usa essa interface, sem credencial pessoal.

**Três diferenças entre as duas interfaces, que só o dado real mostrou:**

- a de integração enxerga a organização inteira, não só a área de quem está logado: a coleta passou a pedir área por área e a gravar só as áreas pedidas (sem área, ela se recusa a rodar);
- quem concluiu o atendimento vem em outro campo;
- as mensagens de um atendimento são pedidas por outro identificador. Com o identificador da interface antiga, a resposta era um erro por item, que a coleta tolerava de propósito ("um item que falha não derruba a rodada"). Todos falhavam, e a rodada terminava como bem-sucedida, com a linha do tempo parada.

Os dois últimos apareceram num **ensaio**: a pipeline inteira rodada numa cópia da base, contra um banco de teste, lendo a interface real por um túnel. Os testes unitários, com respostas simuladas, passavam. Quatro minutos de ensaio evitaram publicar uma ingestão que gravaria todo atendimento novo sem responsável e deixaria de coletar a linha do tempo sem avisar.

**O que mudou de dono.** O catálogo vivo (o que a curadoria promove e a taxonomia acrescenta) passou a morar no volume do serviço, junto com o que a equipe registra pela tela; a cópia no repositório virou retrato. A máquina de desenvolvimento deixou de ser onde a base de produção é feita. Isso tem um custo para quem mede: o grafo de produção anda todo dia, e uma conferência item a item contra uma forma medida na semana anterior já não reproduz exatamente.

**Na tela**, uma linha diz até quando a base vai, quando foi a última atualização, quantos atendimentos entraram e quando é a próxima; se a última rodada falhou, diz o motivo. A primeira rodada no servidor levou dois minutos e trouxe 171 atendimentos.

## 11. O que generalizar para o framework

- **Estado de pipeline e ingestão incremental:** feito (seção 3).
- **Consolidação incremental por partição, com fusão:** proposta (seção 7.1).
- **Cache do LLM pelo hash do prompt:** hoje fica na instância; pode virar parte do `PromptCache`.
- **Registro de uso por chamada:** tokens de entrada, de cache e de saída, além do custo total. Hoje a instância só soma o custo. Sem esse registro, a diferença da seção 8 não teria como ser explicada.
- **Catálogo por partição no prompt de extração:** necessário para escalar para muitas áreas (seção 8).
- **Protocolo de calibração** com gabarito independente, critério prévio e piso de ruído medido (seção 9), como etapa reaproveitável.
- **Concordância entre modelos como ranqueador de curadoria:** rótulos fora do catálogo propostos de forma independente por famílias diferentes de modelo são as melhores candidatas a ação nova (seção 9). Sai de graça de qualquer calibração multi-modelo.
- **Curadoria de conhecimento não mapeado como etapa do framework** (seção 10): decisão posterior à leitura e por bloco, quatro saídas (alias, novo, revisar, descartar), entrada com definições e limites, travas de aplicação fora do prompt, registro só de acréscimos e medição de estabilidade por repetição.
- **Proveniência na ancoragem:** distinguir o que a leitura ancorou do que foi resolvido depois (alias, forma normalizada), guardando o rótulo original e um desconto.
- **Medir antes de adotar embedding:** recuperação, falsos amigos, limiar dentro e fora da amostra, agrupamento, tema e custo. Neste caso a memória de sinônimos rendeu mais que o modelo.
- **Trilha de decisão como subproduto da execução** (seção 10.11): o cliente do grafo grava as consultas dentro de um bloco aberto por quem pede, e cada etapa anota a pergunta, a resposta e os números. A explicação mostrada ao usuário é esse registro, com custo zero quando ninguém pede.
- **Validar a decisão já tomada antes de aplicá-la** (seção 10.11): quando a escolha é de quem opera (custo contra qualidade), guardar uma amostra intocada para conferir, com limites escritos antes, que a troca não traz surpresa.
- **Explorar no dado já visto antes de construir, e não parar no primeiro negativo** (seção 10.11): contar casos verdadeiros e falsos de uma ideia nas amostras gastas custa minutos; mas um negativo com uma forma e um critério só não é um negativo da ideia. Antes de descartar: outra forma do sinal, usos mais fracos (recuo, entrada no grupo) e um critério de acerto menos estreito.
- **Sinal que depende de uma prática: condicionar ao histórico recente do próprio sinal** (seção 10.11). Um sinal que funciona num período e inverte no outro não é ruído; é uma prática que mudou, e a regra pode perguntar "isto tem valido para esta pessoa nos últimos meses?". Aqui a ideia melhorou o resultado medido e ainda assim não passou na revisão: fica como hipótese de desenho, não como resultado.
- **Medir onde a regra vai rodar** (seção 10.11). Uma regra avaliada em todos os itens e executada só num subconjunto (os que continuam abertos quando o lote passa) pode dever todo o seu ganho aos itens que ela nunca verá. O recorte de execução entra na definição da amostra, antes do teste.
- **Unidade de análise: itens repetidos da mesma pessoa não são independentes.** Um p pequeno por item pode ser um episódio de uma pessoa só. Reportar também por pessoa e por período.
- **Ensaio da pipeline em cópia, com a fonte real** (seção 10.13): antes de mover uma pipeline de ambiente ou de fonte, rodá-la inteira numa cópia da base contra um banco de teste. Respostas simuladas confirmam o que o autor já supunha sobre a fonte.
- **Tolerância por item com alarme no total** (seção 10.13): "um item que falha não derruba a rodada" precisa do complemento "todos falharem derruba". Sem ele, a troca de fonte vira falha silenciosa, e o cursor anda.
- **Fonte que enxerga mais do que o necessário: filtrar na coleta** (seção 10.13), não depois. O que não é da partição pedida não deve chegar ao disco.
- **Régua extrínseca para o vocabulário** (seção 10.6): avaliar um mapeamento rótulo → conceito pelo efeito numa variável que o dado já traz e que não depende de opinião (aqui, quem resolveu), em teste temporal e pareado. Declarar o que a régua não enxerga.

## 12. Diário

- **2026-12-21**
  - Roteador oficial testado na área piloto.
  - Peso por data, decisões da equipe, aprendizado com recusas e grupo de retirada implementados.
  - Pipelines de construção e ingestão incremental como instância do framework.
- **2026-12-22**
  - Segunda área importada de homologação; competências consolidadas por área, depois do incidente da seção 7.1.
  - Checagem de fatos-chave e matriz de responsabilidade.
  - Plano de ação em fases: robustez, cobertura, operação e custo.
  - Front em Next.js com telas separadas.
  - Prompt do roteador enxugado e medido.
  - Publicação no servidor interno, com Neo4j compartilhado e token do LLM do time.
  - Estimativa de custo para a PUC inteira.
  - Calibração do extrator: afinação com 8 combinações; o escolhido pelo critério prévio é o Haiku 5.5 com esforço baixo, aprovado também na validação (cerca de 1/12 do custo do Sonnet).
- **2026-12-24**
  - Extração do histórico da área piloto em fatias, com o extrator barato. Primeira fatia: 2.158 atendimentos por US$ 1,71; a curadoria criou 106 ações novas, 84 com um caso só.
  - Régua de quem resolveu levada para o repositório da instância. Mais histórico não melhora a indicação; a cascata da triagem já é o melhor agrupamento medido.
  - Tela de revisão do catálogo pela equipe, com as respostas valendo por cima da curadoria.
  - Custo para a organização inteira refeito: cerca de US$ 300 para seis meses de todas as áreas.
  - Regra candidata do prompt (só ação nova com dois atendimentos) testada por releitura de 217 atendimentos e descartada: os pedidos das ações tiradas caem em ações genéricas em vez de irem à curadoria, e a economia é de 9%.
  - Revisão do catálogo distribuída por pessoa: cada pergunta vai para quem concluiu os atendimentos de onde ela saiu.
  - Ciclo de testes com um agente por etapa, protocolo comum, validação separada e revisor independente: nenhuma troca aplicada; a validação derrubou um ganho de p = 0,039, três réguas ficaram perto do trivial e o revisor corrigiu a leitura que o orquestrador fez dos resultados.
  - Segunda e terceira rodadas: um candidato anunciado como melhora foi rebaixado a "plausível, não confirmado" (critério escrito depois de ver parte do dado); com o critério fixado antes e amostras de 720 itens, duas regras sem LLM passaram, e uma entrou no sistema.
- **2026-12-25**
  - Quarta rodada: a leitura da tela passa para o modelo barato, validada antes em 80 atendimentos guardados (cinco condições escritas antes; 7% do custo).
  - Busca tolerante do nome: descartada na primeira exploração e reaberta a pedido de quem usa. A segunda passada achou outro nome no atendimento (quem o abriu) e uma regra que ganhava sem perder (0 × 10 em 3.069 atendimentos antigos); um segundo revisor a barrou (a régua não media onde a regra roda; duas pessoas num episódio só; critério escrito depois de uma olhada). Plausível, não confirmada, desligada.
  - "Resolve na triagem" implementada com as condições do revisor: quem faz a triagem é declarado pela equipe, a indicação corroborada não é trocada, a linha do tempo atrasada avisa.
  - Árvore de decisão na tela: cada passo da triagem com a pergunta, a resposta, os números e as consultas ao grafo que rodaram.
  - Parecer do revisor antes de publicar: dois defeitos na regra nova, cinco textos da árvore que afirmavam o que o código não fez, a indicada fora do próprio grupo, e a correção da conclusão sobre a busca tolerante (havia caso, no segundo nome).
  - A árvore de decisão mostrou, por uma pergunta de quem usa, que o pedido sem histórico ia para o cadastro em ordem alfabética (3 certos em 83). Validado em atendimentos novos: quem concluiu os pedidos parecidos e, sem parecido, quem mais concluiu (1 × 17 e 1 × 12); a pessoa que a equipe declara para a triagem passa a receber os temas novos.
  - Mais histórico não melhora esse caso; o dado que falta é a unidade de quem pede, medida escondendo o campo onde ele existe.
- **2026-12-26**
  - A ingestão diária passa a rodar dentro do serviço publicado, lendo o sistema de origem por uma interface de integração sem credencial pessoal. Ensaiada antes numa cópia da base: o ensaio pegou dois defeitos que os testes não viam (o campo de quem concluiu e o identificador das mensagens, que falhava em silêncio). Primeira rodada: 171 atendimentos em dois minutos.
- **2026-12-23**
  - Efeito da leitura do Haiku nas etapas seguintes. No roteamento final, a diferença fica dentro do ruído, que o próprio Sonnet mostra ao oscilar 6 casos em 256. Em quem resolve, a perda é de cerca de 2 pontos. Falta o grafo construído com o Haiku.
  - Sonnet "sem thinking": o CLI não desliga o raciocínio adaptativo, e a saída ficou igual. O custo é preço por token, não raciocínio.
  - Doze combinações GPT na mesma régua, via Codex CLI isolado. Nenhuma passa na ancoragem; a mais próxima é o gpt-6-luna com a variante "conter" (90,2% contra o mínimo de 90,7%), a cerca de metade do custo do Haiku. O Haiku 5.5 com esforço baixo continua sendo o escolhido.
  - Afinação de prompt para os baratos: a variante "ancorar" leva o Haiku low a 97,5% de ancoragem na validação (acima do Sonnet) pelo mesmo custo, e vira o escolhido. O gpt-6-luna com "ancorar" passa na afinação por 0,2 ponto e cai na validação: overfitting de prompt, pego pelo protocolo.
  - Ações fora do catálogo consolidadas como candidatas à curadoria, ranqueadas pela concordância entre famílias de modelo.
  - Régua sem LLM para a curadoria (quem resolveu, temporal e pareada): a curadoria vale 9 pontos, descer para o tema quando a ação não tem histórico melhora, e a régua não distingue a curadoria nova da antiga. Pesquisa de literatura sobre consolidação periódica do catálogo: medir a taxa de duplicata real antes de construir.
  - Catálogo vivo (seção 10): revisão do fluxo de acrescidos, auditoria das decisões, experimento de embedding e pesquisa de literatura em paralelo. Curadoria reescrita (uma ocorrência basta, quatro decisões, definições na entrada, descarte só do vago, travas no código, registro das decisões) e aplicada pelo consenso de duas rodadas. Embedding medido e deixado de fora: a memória de sinônimos rende mais que o modelo.
