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

- **Triagem:** o pedido, para onde vai, os fatos-chave e quem resolve, com o grupo de retirada;
- **Competências:** o catálogo, com dono e natureza;
- **Matriz de responsabilidade:** módulo × tipo de pedido → área;
- **Equipes:** perfil declarado ou inferido;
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

## 10. O que generalizar para o framework

- **Estado de pipeline e ingestão incremental:** feito (seção 3).
- **Consolidação incremental por partição, com fusão:** proposta (seção 7.1).
- **Cache do LLM pelo hash do prompt:** hoje fica na instância; pode virar parte do `PromptCache`.
- **Registro de uso por chamada:** tokens de entrada, de cache e de saída, além do custo total. Hoje a instância só soma o custo. Sem esse registro, a diferença da seção 8 não teria como ser explicada.
- **Catálogo por partição no prompt de extração:** necessário para escalar para muitas áreas (seção 8).
- **Protocolo de calibração** com gabarito independente, critério prévio e piso de ruído medido (seção 9), como etapa reaproveitável.
- **Concordância entre modelos como ranqueador de curadoria:** rótulos fora do catálogo propostos de forma independente por famílias diferentes de modelo são as melhores candidatas a ação nova (seção 9). Sai de graça de qualquer calibração multi-modelo.

## 11. Diário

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
- **2026-12-23**
  - Efeito da leitura do Haiku nas etapas seguintes. No roteamento final, a diferença fica dentro do ruído, que o próprio Sonnet mostra ao oscilar 6 casos em 256. Em quem resolve, a perda é de cerca de 2 pontos. Falta o grafo construído com o Haiku.
  - Sonnet "sem thinking": o CLI não desliga o raciocínio adaptativo, e a saída ficou igual. O custo é preço por token, não raciocínio.
  - Doze combinações GPT na mesma régua, via Codex CLI isolado. Nenhuma passa na ancoragem; a mais próxima é o gpt-6-luna com a variante "conter" (90,2% contra o mínimo de 90,7%), a cerca de metade do custo do Haiku. O Haiku 5.5 com esforço baixo continua sendo o escolhido.
  - Afinação de prompt para os baratos: a variante "ancorar" leva o Haiku low a 97,5% de ancoragem na validação (acima do Sonnet) pelo mesmo custo, e vira o escolhido. O gpt-6-luna com "ancorar" passa na afinação por 0,2 ponto e cai na validação: overfitting de prompt, pego pelo protocolo.
  - Ações fora do catálogo consolidadas como candidatas à curadoria, ranqueadas pela concordância entre famílias de modelo.
