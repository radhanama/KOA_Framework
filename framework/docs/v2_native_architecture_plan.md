# Plano de arquitetura nativa da v2

Este plano define o alvo para a `v2 Eric Leao`: preservar as funcionalidades da Eric Leao e executar a orquestracao no estilo `Pipeline + Job + Box`, sem bridge operacional para a `v1`.

## Estado alvo

- A API monta um `PipelineBox` inicial.
- O `PipelineRunner` executa uma composicao de `PipelineJob`.
- Cada `PipelineJob` valida entradas pelo `Box`, executa sua regra de dominio e registra a saida em `box.refs`, `box.stages` e `box.artifacts`.
- A persistencia de execucao fica no `pipeline_run.json`, com `metadata` apenas como compatibilidade.
- A UI conversa com uma unica base: `VITE_V2_API_BASE_URL`.
- Nao existe proxy, subprocesso ou runtime vendorizado da `v1` no caminho principal.

## Fase 1: contrato canonico do Box

Implementado:

- `PipelineReferences` para ids de jobs e recursos.
- `OnboardingOptions`, `BootstrapOptions` e `AnswerOptions` para parametros de execucao.
- `PipelineStageState` para saidas por etapa.
- `PipelineBox.get_ref`, `PipelineBox.set_ref` e `PipelineBox.record_stage`.
- `PipelineRunner` persistindo `refs` e `stages`.

## Fase 2: jobs orientados ao Box

Implementado:

- Os jobs da `v2` leem ids por `box.get_ref`.
- Os jobs da `v2` registram saidas por `box.record_stage`.
- `metadata` permanece apenas para compatibilidade com testes e read models atuais.

Proximo refinamento:

- Extrair a logica interna dos services em componentes menores.
- Fazer cada service receber um contexto de dominio derivado do `Box`, em vez de operar como mini-orquestrador `start_job`.

## Fase 3: API canonica

Implementado:

- `compat.py` removido.
- frontend sem `LEGACY_API_BASE_URL`.
- `docker-compose.yml` sem variaveis legacy.
- runtime vendorizado removido da `v2`.

Proximo refinamento:

- Consolidar rotas fase-a-fase como wrappers finos da camada de aplicacao da `v2`.
- Criar endpoints de leitura transversais para jobs e artefatos, se a UI precisar de um contrato mais uniforme.

## Criterio de pronto

A `v2` pode ser considerada arquiteturalmente consolidada quando:

- nenhum modulo de runtime importa `app.legacy_v1`;
- nenhum endpoint depende de proxy ou subprocesso;
- o frontend usa somente `VITE_V2_API_BASE_URL`;
- cada pipeline central propaga estado por `box.refs` e `box.stages`;
- a validacao end-to-end roda usando apenas backend e frontend da `v2`.
