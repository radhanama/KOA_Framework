# Framework de Busca Contextual com Prolog e LLM

> Inspirado pelos diagramas `Onboarding_v2.webp` e `From_Intent_to_Impact_v8.webp`, este framework transforma textos não estruturados em um grafo de conhecimento consultável, combinando raciocínio simbólico (Prolog) com dados corporativos estruturados.

## Objetivo do framework
O objetivo do framework é **criar uma camada de conhecimento consultável** a partir de textos não estruturados, enriquecida por perguntas de competência e conectada a bases estruturadas da empresa. A partir disso, conseguimos:

- Extrair fatos e relações implícitas em documentos livres.
- Representar esse conhecimento em Prolog, permitindo inferência simbólica.
- Enriquecer esse conhecimento via LLM (perguntas de competência) para descobrir novas relações e funções.
- Integrar o conhecimento simbólico com bancos de dados estruturados já existentes.
- Oferecer uma experiência de busca guiada, onde a LLM ajuda o usuário a formular melhor a pergunta e o motor responde usando **Prolog + dados estruturados**.

## Visão geral do fluxo
1. **Entrada textual (não estruturada)**: capturamos textos não estruturados (documentos, notas, e-mails, contratos, relatórios) e roteamos para uma LLM especializada em extração.
2. **Conversão inicial para Prolog**: a LLM gera fatos e funções em Prolog, criando uma camada simbólica que descreve entidades, eventos, prazos e relacionamentos.
3. **Perguntas de competência**: prompts adicionais são usados para que a LLM gere mais fatos, regras e funções utilitárias em Prolog, enriquecendo a base e criando links entre elementos.
4. **Integração com dados estruturados corporativos**: tabelas e views existentes no banco da empresa são mapeadas para o mesmo vocabulário semântico da camada Prolog.
5. **Consulta guiada pelo usuário**: quando o usuário pergunta, a LLM ajuda a refinar a intenção (desambiguação, recorte de escopo), e o sistema consulta simultaneamente a base Prolog e os dados SQL para responder, retornando uma resposta explicada.

## Diagrama do fluxo
```mermaid
flowchart LR
    UX[(Usuário)] -->|1. pergunta| LLMQ["LLM de refinamento"]
    LLMQ -->|2. define objetivo claro| PLAYER["Pipeline Prolog + DB"]
    subgraph Coleta
        TXT["Textos não estruturados"] -->|3. gerar fatos| LLM["LLM + prompt específico"]
        LLM --> PROLOG["Módulo Prolog inicial"]
    end
    subgraph Enriquecimento
        PROLOG -->|4. perguntas de competência| COMP["LLM QA alvo Prolog"]
        COMP --> PROLOG
        COMP -->|5. novas funções| LINK["Funções de linkagem"]
    end
    subgraph Dados_Suporte
        DB["Banco estruturado da empresa"]
    end
    PLAYER -->|6. consulta| PROLOG
    PLAYER -->|7. consulta| DB
    PLAYER -->|8. responde| UX
    LLMQ --> PLAYER
    TXT --> DB
```

> O diagrama mostra a separação entre a fase de geração simbólica (Prolog) e a fase de consulta híbrida (Prolog + banco). Os arquivos `Onboarding_v2.webp` e `From_Intent_to_Impact_v8.webp` podem ser consultados para comparar o estilo e a nomenclatura visual desejados.

## Componentes principais do framework

### 1. Camada de entrada e preparação de texto
**Responsabilidade:** receber textos não estruturados e prepará-los para a LLM de extração.

- Fontes possíveis: contratos, e-mails, relatórios, documentação técnica, atas de reunião.
- Passos típicos:
  - normalização (encoding, remoção de caracteres estranhos),
  - segmentação por parágrafos/seções,
  - anotação opcional (metadados de origem: autor, data, sistema).
- Saída: blocos de texto com metadados prontos para serem enviados à LLM.

### 2. LLM de conversão para Prolog
**Responsabilidade:** transformar blocos de texto em fatos e regras Prolog.

- Entrada: trecho de texto + contexto (domínio, tipo de documento, instruções de saída).
- Prompt típico (alto nível):
  - identificar entidades, relações, datas, condições;
  - gerar fatos no formato acordado, por exemplo:
    - `entidade(id, tipo, atributos...).`
    - `relacao(tipo, origem, destino, atributos...).`
  - gerar funções/regra Prolog que encapsulam lógicas comuns ou inferências necessárias.
- Saída: código Prolog validável (arquivo `.pl` ou string) com:
  - fatos brutos extraídos,
  - regras derivadas diretamente do texto.

### 3. Camada de perguntas de competência (enriquecimento Prolog)
**Responsabilidade:** enriquecer a base Prolog além do que está explicitamente no texto.

- Usa uma lista de **perguntas de competência** pré-definidas ou geradas dinamicamente, como:
  - "Que tipos de vínculo existem entre [Entidade A] e [Entidade B]?"
  - "Quais são as condições de exceção para este tipo de cláusula?"
  - "Que agregações são úteis para acompanhar este indicador?"
- A LLM responde usando o texto, o contexto de domínio e o próprio Prolog gerado até então.
- A saída é traduzida novamente em:
  - novos fatos (ex.: mapeamento de categorias, impactos, responsabilidades),
  - novas regras/funções (ex.: `risco_alto/1`, `impacto_em/2`, funções de linkagem entre documentos e entidades).
- Resultado: uma base Prolog mais rica, preparada para responder perguntas mais complexas.

### 4. Base Prolog consolidada
**Responsabilidade:** ser o "cérebro simbólico" do framework.

- Contém:
  - fatos extraídos diretamente dos textos,
  - fatos derivados por perguntas de competência,
  - regras utilitárias e de inferência.
- Deve ser:
  - versionada (histórico de mudanças),
  - validada (consistência entre regras),
  - observável (logs de consultas, tempos de resposta).

### 5. Camada de dados estruturados (banco corporativo)
**Responsabilidade:** fornecer contexto adicional que não está (ou não deve estar) somente em textos.

- Exemplos de tabelas: clientes, contratos, funcionários, sistemas, eventos de negócio.
- Integração:
  - adaptadores que expõem consultas específicas (views, procedures, APIs),
  - mapeamento semântico entre campos do banco e conceitos Prolog.
- O objetivo é permitir que o motor de busca faça perguntas como:
  - "Quais contratos (SQL) têm cláusulas de risco alto (Prolog)?"
  - "Quais times (SQL) estão relacionados a decisões críticas identificadas em atas (Prolog)?"

### 6. Motor de consulta híbrido (Prolog + DB)
**Responsabilidade:** orquestrar a execução de consultas simultâneas em Prolog e na base estruturada.

- Entrada: intenção refinada da pergunta do usuário.
- Passos:
  - traduzir a intenção em:
    - consultas Prolog (regras já modeladas),
    - queries SQL parametrizadas;
  - executar as duas consultas;
  - combinar resultados, resolvendo conflitos e duplicidades.
- Saída: resultado agregado, com metadados de origem (de qual fonte veio cada parte da resposta).

### 7. LLM de refinamento de pergunta (interface com o usuário)
**Responsabilidade:** atuar entre o usuário e o motor híbrido, ajudando a transformar perguntas vagas em intenções claras.

- Exemplos de tarefas:
  - pedir clarificações quando a pergunta for ambígua;
  - sugerir filtros ou recortes (tempo, área, unidade de negócio);
  - traduzir jargão de negócio em termos que o Prolog/SQL entendam.
- Comunicação típica:
  1. Usuário faz uma pergunta em linguagem natural.
  2. A LLM propõe reformulações e pergunta se a interpretação está correta.
  3. Após confirmação, a intenção refinada segue para o motor híbrido.

## Fluxos de ponta a ponta

### Fluxo 1: ingestão de novos textos
1. Usuário ou sistema envia documentos para a camada de entrada.
2. Os textos são normalizados e segmentados.
3. Cada segmento é enviado à LLM de conversão em Prolog.
4. O Prolog gerado é validado sintaticamente e armazenado na base Prolog consolidada.
5. Periodicamente, ou quando configurado, o módulo de perguntas de competência roda sobre esse material e enriquece a base.

### Fluxo 2: sincronização com dados estruturados
1. Novos registros ou alterações no banco corporativo são detectados (via triggers, CDC, ou rotinas batch).
2. Adaptadores atualizam visões e caches usados pelo framework.
3. Mapeamentos semânticos são atualizados para manter alinhamento com a ontologia/Prolog.

### Fluxo 3: pergunta do usuário e resposta
1. Usuário faz uma pergunta em linguagem natural na interface (chat, portal ou API).
2. A LLM de refinamento analisa a pergunta, identifica intenções e possíveis ambiguidades.
3. Se necessário, volta ao usuário com perguntas de clarificação.
4. Com a intenção refinada, o motor de consulta:
   - monta queries Prolog adequadas,
   - monta queries SQL adequadas.
5. Executa as consultas em paralelo e agrega os resultados.
6. Opcionalmente, envia os resultados brutos para a LLM resumir e contextualizar.
7. Entrega a resposta final ao usuário com explicações ("de onde veio cada parte" e quais regras/queries foram usadas).

## Boas práticas de implementação

- **Separação clara de responsabilidades**: manter módulos separados para ingestão, Prolog, banco de dados e interface LLM.
- **Versionamento do conhecimento**: versionar arquivos Prolog e schemas de banco para saber "o que o sistema sabia" em cada momento.
- **Testes automáticos**:
  - testes de unidade para regras Prolog (consultas esperadas),
  - testes de integração para queries híbridas (Prolog + SQL).
- **Monitoramento**:
  - métricas de latência por camada (LLM, Prolog, SQL),
  - taxa de sucesso da conversão texto→Prolog,
  - métricas de satisfação do usuário (feedback explícito ou implícito).

## Observabilidade e métricas
- **Qualidade do prompt**: taxa de sucesso na conversão de texto em fatos validáveis.
- **Cobertura do Prolog**: percentual de tópicos com regras bem definidas.
- **Latência da consulta**: tempo médio de resposta fusionando Prolog + SQL.
- **Feedback do usuário**: classificações de relevância ajudam a calibrar os prompts de competência.

## Próximos passos e extensões
- Automatizar testes de consistência entre Prolog e SQL.
- Adicionar um dashboard para visualizar a cobertura dos fatos.
- Evoluir a LLM para sugerir visualizações ou sumarizações a partir dos fatos gerados.

## Referências visuais
1. `Onboarding_v2.webp` — use como referência de fluxo linear de onboarding e sessões guiadas.
2. `From_Intent_to_Impact_v8.webp` — modelo conceitual de intenção à ação, útil para alinhar a experiência do usuário final.

> Assumimos que os diagramas originais reforçam a separação entre aquisição de conhecimento, enriquecimento e consulta guiada.
