# Eric Leao v2 Backend

Esta pasta abriga a arquitetura da `v2 Eric Leao`, separada fisicamente da `v1`.

## Objetivo desta base

- manter a `v1` intocada
- executar o backend no estilo `Pipeline + Job + Box`
- usar a `v2` como runtime unico para API, pipelines, artefatos e frontend
- evitar proxy, subprocesso ou runtime vendorizado da `v1`

## Estrutura atual

```text
backend/
|-- app/
|   |-- core/          # utilitarios e paths locais da v2
|   |-- api/           # API nativa da v2
|   |-- v2/
|   |   |-- pipeline/  # Box, Job, Pipeline, Runner
|   |   |-- jobs/      # jobs concretos
|   |   `-- orchestration/
|   |-- execute_onboarding/
|   |-- generate_ontology_bootstrap/
|   |-- generate_ufo_projection/
|   |-- extract_semantic_requirements/
|   |-- generate_semantic_bridge/
|   |-- generate_knowledge_base/
|   |-- generate_semantic_ground/
|   |-- generate_competency_questions/
|   `-- generate_answers/
`-- tests/
```

## Estado atual

- a API da `v2` sobe sem bridge de `v1`
- o frontend aponta para uma unica base de API da `v2`
- o `PipelineBox` tem referencias, opcoes e estados de etapa tipados
- os jobs da `v2` compartilham estado via `Box` e persistem `refs`/`stages` no `pipeline_run.json`
- a camada antiga de compatibilidade por subprocesso foi removida do runtime da `v2`

## Proxima migracao recomendada

O passo restante de pureza arquitetural e refinar o miolo de cada fase para reduzir services monoliticos e extrair componentes menores, como loaders, builders, validators e stores. A orquestracao externa ja esta centralizada em `Pipeline + Job + Box`.
