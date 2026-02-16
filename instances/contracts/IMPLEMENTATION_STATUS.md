# 🚀 KOA Framework - Implementação da Nova Pipeline

## ✅ O Que Foi Implementado

### 1. Análise Completa dos Novos Notebooks
- ✅ Analisados todos os 6 notebooks da pasta `new_notebooks/`
- ✅ Identificadas mudanças estruturais no processo
- ✅ Documentadas diferenças em relação ao processo anterior

### 2. Preparação dos Dados
- ✅ **Contratos convertidos**: 4 PDFs → TXT
  - `Contrato OCS 076_2023 - Plataforma de Integração (IBM).txt`
  - `Contrato OCS 134_2023 - Daten.txt`
  - `Contrato OCS 136_2020 - Zoom Tecnologia (Service Desk).txt`
  - `Contrato OCS 167_2023 - BTV notebooks Positivo.txt`

### 3. Ontologia UFO
- ✅ **Criado**: `data/modelos/UFO_Service_Contract_Ontology_v2.pl`
- Inclui:
  - Classes UFO (agent, social_entity, legal_moment, etc.)
  - Relações Hohfeldianas (duty_to_act, right_to_action, etc.)
  - Papéis contratuais (service_customer_role, hired_service_provider_role)
  - Predicados para estrutura de contratos

### 4. Estrutura da Nova Pipeline
- ✅ **Criado**: `koa_framework/pipelines/new_pipeline.py`
  - Classe `KOANewPipeline` orquestrando as 6 etapas
  - Configuração via `PipelineConfig`
  - Rastreamento de resultados por etapa

### 5. Stage 1 - Onboarding (COMPLETO ✅)
- ✅ **Implementado**: `koa_framework/pipelines/stage1_onboarding.py`
- Funcionalidades:
  - Leitura de contratos TXT
  - Chamada ao Gemini com prompt estruturado (10 regras STRICT)
  - Suporte multi-part generation (até 6 continuações)
  - Merge inteligente por overlap de linhas
  - Detecção de truncamento e marcador `%% CONTINUE`
  - Geração de modelos Prolog base

### 6. Placeholders para Stages 2-6
- ✅ **Criado**: `koa_framework/pipelines/stage_placeholders.py`
- Stubs para todas as etapas restantes
- Referências aos notebooks correspondentes

### 7. Documentação
- ✅ **Criado**: `instances/contracts/NEW_CHANGES.md`
  - Detalhamento completo das mudanças
  - Comparação antes/depois
  - Checklist de implementação
  
- ✅ **Criado**: `instances/contracts/run_new_pipeline.py`
  - Script executável de demonstração
  - Verificações de pré-requisitos
  - Mensagens claras sobre status da implementação

---

## ⚠️ O Que Falta Implementar

### Stage 2: Ontology Bootstrapping
**Status**: Não implementado  
**Referência**: `new_notebooks/2_KOA_Ontology_Bootstrapping.ipynb`

**Tarefas**:
1. Implementar parsing de cláusulas Prolog (`split_prolog_clauses`)
2. Extrair assinaturas de predicados (`collect_predicates_from_prolog`)
3. Coletar vocabulário:
   - `allowed_metadata_key/1` de `contract_metadata/3`
   - `allowed_fact_type/1` de `contract_clause_fact/5`
4. Gerar TBox estrutural com base IRI
5. Gerar seção de vocabulário congelado
6. Salvar `KOA_ontology_bootstrap.pl`

**Arquivo a criar**: `koa_framework/pipelines/stage2_bootstrap.py`

### Stage 3: Onboarding from Bootstrap
**Status**: Não implementado  
**Referência**: `new_notebooks/3_KOA_Onboarding_from_Bootstrap.ipynb`

**Tarefas**:
1. Implementar `ModelGenerationAgent`:
   - Receber bootstrap + exemplo
   - Construir prompt combinando ontologia e exemplo
   - Multi-part generation (2 partes default)
   - Deduplicação de linhas
2. Processar todos os contratos exceto o exemplo
3. Salvar `KOA_<contrato>_bootstrap.pl`

**Arquivo a criar**: `koa_framework/pipelines/stage3_onboarding_bootstrap.py`

### Stage 4: Onboarding from UFO (MAIS COMPLEXO)
**Status**: Não implementado  
**Referência**: `new_notebooks/4_KOA_Onboarding_from_UFO.ipynb` (1180 linhas!)

**Tarefas**:
1. Parsing de contratos Prolog:
   - `parse_contract_clause_facts`
   - `parse_contract_metadata_facts`
   - `extract_contract_clauses`
2. Inferência de partes e papéis:
   - `infer_partes_and_roles_pt`
   - Normalização de agentes
3. Mapeamento determinístico:
   - `UFO_RULES_BY_PREDICATE` (rulesets)
   - `generate_ufo_abox_from_model`
4. Enrichment via LLM (opcional mas recomendado):
   - `build_clause_enrichment_prompt`
   - `parse_clause_enrichment_json`
   - `emit_enrichment_facts`
   - Validação de vocabulário (ALLOWED_REL_TYPES, ALLOWED_BEARERS)
5. Construção do modelo final:
   - Ontologia base UFO (limpa)
   - ABox determinístico
   - LLM enrichment facts
   - Rastreio (fatos originais)
   - Correlações (`legal_relation_instance/4`)
   - Inventário KOA (`koa_predicate/3`)
6. Salvar `KOA_UFO_<contrato>.pl`

**Arquivo a criar**: `koa_framework/pipelines/stage4_onboarding_ufo.py` (complexo!)

### Stage 5: Semantic Unpacking
**Status**: Não implementado  
**Referência**: `new_notebooks/5_KOA_Semantic_Unpacking.ipynb`

**Tarefas**:
1. Implementar chunking de texto:
   - `chunk_text` (6000 chars, 300 overlap)
2. Schema canônico JSON (JSON Schema Draft 2020-12):
   - concepts, entities, relations, constraints, taxonomies, decision_rules, question_frames
3. Extração via Gemini:
   - Prompt com schema
   - Validação com `jsonschema`
4. Normalização:
   - IDs estáveis (hash)
   - Deduplicação
5. Exportação:
   - `KOA_semantic_requirements_normalized.yml` (YAML)
   - `KOA_semantic_requirements_normalized.pl` (Prolog)

**Arquivo a criar**: `koa_framework/pipelines/stage5_semantic_unpacking.py`

### Stage 6: Semantic Ground Bootstrapping
**Status**: Não implementado  
**Referência**: `new_notebooks/6_KOA_Semantic_Ground_Bootstrapping.ipynb`

**Tarefas**:
1. Parsing de requisitos:
   - `frame_intent/2`, `frame_question/2`
   - `concept_label/2`, `concept_definition/2`
2. Parsing de contrato UFO:
   - `clause_of/2`, `clause_extracted_text/2`
   - `koa_predicate/3`
3. Matching lexical (tokens):
   - Normalização de texto
   - Tokenização
   - Cálculo de intersecção
4. Geração de ponte:
   - `bridge_*` predicates
   - Top-k matches
5. Camada normativa:
   - `requirement/1`, `question_requires/2`
   - `requirement_threshold/2`
   - `satisfied/1`, `evidence_clause_for_requirement/5`
   - `derive_criticidade/1`, `justification/2`
6. Salvar `KOA_semantic_ground.pl`

**Arquivo a criar**: `koa_framework/pipelines/stage6_semantic_ground.py`

---

## 📋 Ordem Recomendada de Implementação

1. **Stage 2** (Bootstrapping) - Relativamente simples, parsing + geração
2. **Stage 3** (Onboarding Bootstrap) - Similar ao Stage 1
3. **Stage 5** (Semantic Unpacking) - Independente do Stage 4
4. **Stage 4** (UFO) - Mais complexo, requer tempo
5. **Stage 6** (Semantic Ground) - Depende de 4 e 5

---

## 🔧 Como Executar (Parcial)

### Pré-requisitos
```bash
# Instalar dependências
pip install google-generativeai pyyaml jsonschema

# Configurar API Key
export GOOGLE_API_KEY="sua-chave-aqui"
```

### Executar Stage 1
```bash
cd /home/radha/Projects/quempuc/KOA_Framework
python instances/contracts/run_new_pipeline.py
```

**Output esperado**:
- `data/modelos/KOA_Contrato_OCS_076_2023_-_Plataforma_de_Integração_(IBM).pl`
- `data/modelos/KOA_Contrato_OCS_134_2023_-_Daten.pl`
- (Stage 2-6 vão falhar com NotImplementedError)

---

## 📚 Recursos Criados

### Arquivos Implementados
```
data/modelos/
  └── UFO_Service_Contract_Ontology_v2.pl     [✅ NOVO]

koa_framework/pipelines/
  ├── new_pipeline.py                          [✅ NOVO]
  ├── stage1_onboarding.py                     [✅ COMPLETO]
  └── stage_placeholders.py                    [✅ STUBS]

instances/contracts/
  ├── NEW_CHANGES.md                           [✅ NOVO]
  ├── run_new_pipeline.py                      [✅ NOVO]
  └── IMPLEMENTATION_STATUS.md                 [✅ ESTE ARQUIVO]

data/contratos/
  ├── Contrato OCS 076_2023 - *.txt           [✅ CONVERTIDO]
  ├── Contrato OCS 134_2023 - *.txt           [✅ CONVERTIDO]
  ├── Contrato OCS 136_2020 - *.txt           [✅ CONVERTIDO]
  └── Contrato OCS 167_2023 - *.txt           [✅ CONVERTIDO]
```

### Notebooks de Referência
```
new_notebooks/
  ├── 1_KOA_Onboarding.ipynb                  [📖 Base do Stage 1 ✅]
  ├── 2_KOA_Ontology_Bootstrapping.ipynb      [📖 Base do Stage 2 ⏳]
  ├── 3_KOA_Onboarding_from_Bootstrap.ipynb   [📖 Base do Stage 3 ⏳]
  ├── 4_KOA_Onboarding_from_UFO.ipynb         [📖 Base do Stage 4 ⏳]
  ├── 5_KOA_Semantic_Unpacking.ipynb          [📖 Base do Stage 5 ⏳]
  └── 6_KOA_Semantic_Ground_Bootstrapping.ipynb [📖 Base do Stage 6 ⏳]
```

---

## 🎯 Próximos Passos

### Imediato
1. Testar Stage 1 com os contratos reais
2. Validar modelos Prolog gerados
3. Ajustar prompts se necessário

### Curto Prazo
1. Implementar Stage 2 (Bootstrapping)
2. Implementar Stage 3 (Bootstrap Onboarding)
3. Testar pipeline até Stage 3

### Médio Prazo
1. Implementar Stage 5 (Semantic Unpacking)
2. Implementar Stage 4 (UFO) - mais complexo
3. Implementar Stage 6 (Semantic Ground)
4. Testar pipeline completo

### Longo Prazo
1. Otimizações e refatorações
2. Testes unitários
3. Documentação completa
4. Integração com interface gráfica
5. Deploy e produção

---

## 📊 Status Geral

| Stage | Nome | Status | Complexidade | Tempo Estimado |
|-------|------|--------|--------------|----------------|
| 1 | Onboarding | ✅ Completo | Média | - |
| 2 | Bootstrap | ⏳ Pendente | Baixa | 4-6 horas |
| 3 | Bootstrap Onboarding | ⏳ Pendente | Média | 4-6 horas |
| 4 | UFO Onboarding | ⏳ Pendente | **Alta** | 12-16 horas |
| 5 | Semantic Unpacking | ⏳ Pendente | Média | 6-8 horas |
| 6 | Semantic Ground | ⏳ Pendente | Média | 6-8 horas |

**Total Estimado**: 32-44 horas de implementação

---

## 🤝 Contribuindo

Para implementar os stages pendentes:

1. Leia o notebook correspondente em `new_notebooks/`
2. Identifique funções principais
3. Crie o módulo em `koa_framework/pipelines/stageN_*.py`
4. Implemente as funções seguindo o padrão do Stage 1
5. Teste isoladamente
6. Integre com `new_pipeline.py`
7. Teste o pipeline completo

---

## 📞 Contato e Suporte

Para dúvidas sobre a implementação:
- Consulte os notebooks em `new_notebooks/`
- Veja exemplos no código do Stage 1
- Consulte a documentação do Gemini API
- Revise `NEW_CHANGES.md` para detalhes técnicos

---

**Última atualização**: Fevereiro 2026  
**Versão**: 1.0 (Implementação Parcial)
