# Changelog do Framework KOA

---

# Atualização: Pipeline de 6 Etapas para Contratos BNDES

**Data:** Fevereiro de 2026  
**Commit:** `8e8b256`  
**Status:** ✅ Implementado, testado e executado com 4 contratos reais

## O que foi pedido

O usuário forneceu **6 novos notebooks** (`new_notebooks/1-6`) que redesenhavam o processo de onboarding ontológico. O pedido, feito ao longo de várias iterações, foi:

1. Analisar os 6 notebooks e entender o novo processo.
2. Implementar como módulos Python dentro do framework existente (padrão Job/Pipeline/Box), **atualizando Jobs existentes** em vez de criar duplicações.
3. Executar a pipeline completa com 4 contratos reais do BNDES e garantir funcionamento ponta a ponta.
4. Auditar a fidelidade comparando cada Job com seu notebook de referência.
5. Corrigir divergências encontradas (etapas 5 e 6 estavam simplificadas demais).
6. Renomear módulos para nomes descritivos (sem prefixos `stage1_`, `stage2_`, etc.).

## O novo processo (6 etapas)

| # | Etapa | Entrada | Saída | LLM? |
|---|-------|---------|-------|------|
| 1 | **Onboarding Gemini** | Contrato .txt | Prolog base (.pl) | Sim |
| 2 | **TBox Bootstrap** | Modelo gold .pl | Vocabulário congelado (.pl) | Não |
| 3 | **Onboarding Guiado** | .txt + TBox + exemplo | Prolog consistente (.pl) | Sim |
| 4 | **Grounding UFO** | Prolog etapa 3 + ontologia UFO | Prolog com UFO (.pl) | Sim (enriquecimento) |
| 5 | **Extração Semântica** | Texto de requisitos | JSON + YAML + Prolog | Sim (JSON Schema) |
| 6 | **Ponte Semântica** | Prolog requisitos + modelos UFO | Prolog bridge (.pl) | Não (scoring lexical) |

## O que foi feito

### Módulos de lógica criados (`koa_framework/pipelines/`)

Cada módulo contém a lógica de uma etapa. Os Jobs importam e delegam a eles.

| Módulo | Linhas | Descrição |
|--------|--------|-----------|
| `gemini_onboarding.py` | 242 | Lê .txt, chama Gemini com prompt de 10 regras, multi-part com `%% CONTINUE`, merge por overlap |
| `tbox_bootstrap.py` | 342 | Puro Python: parser Prolog, extrai signatures (name/arity), metadata keys, fact types → TBox congelada |
| `guided_onboarding.py` | 181 | Gemini com bootstrap + example few-shot, multi-part, dedup |
| `ufo_grounding.py` | 771 | ABox determinístico (UFO roles, Hohfeldian) + enriquecimento LLM cláusulas + inventário predicados |
| `semantic_extraction.py` | 640 | Gemini + JSON Schema canônico (7 tipos: concepts, entities, relations, constraints, taxonomies, decision_rules, question_frames), validação jsonschema, normalização SHA1, export JSON/YAML/Prolog |
| `semantic_bridge.py` | 465 | Parser Prolog, tokenização Unicode, scoring lexical (2×id + 1×texto), sinônimos por intent, bridge facts Prolog, utility rules |

### Jobs atualizados (`koa_framework/pipeline/jobs/`)

| Job | Importa de | Status |
|-----|------------|--------|
| `onboarding_job.py` | `gemini_onboarding` | Atualizado |
| `ontology_bootstrap_job.py` | `tbox_bootstrap` | Atualizado |
| `bootstrap_guided_onboarding_job.py` | `guided_onboarding` | Atualizado |
| `ufo_onboarding_job.py` | `ufo_grounding` | **Novo** |
| `semantic_unpacking_job.py` | `semantic_extraction` | **Reescrito** (antes: regex simples) |
| `semantic_bridge_job.py` | `semantic_bridge` | **Reescrito** (antes: OWL/Turtle via LLM) |

### Outros arquivos modificados

| Arquivo | Mudança |
|---------|---------|
| `pipeline/box.py` | Campos: `ufo_ontology_file`, `ontology_bootstrap_file`, `semantic_requirements_file`, `semantic_bridge_file`, `competency_questions_file`, `artifacts: Dict` |
| `pipelines/complete_onboarding_pipeline.py` | Reescrito para orquestrar os 6 Jobs |
| `.gitignore` | Adicionado `.env` para proteger API key |

### Scripts de execução (`instances/contracts/`)

| Script | Propósito |
|--------|-----------|
| `run_complete_pipeline.py` | Executa as 6 etapas do zero |
| `run_from_stage4.py` | Executa etapas 4-6 com modelos existentes |
| `run_from_stage5.py` | Executa etapas 5-6 com modelos existentes |

### Preparação de dados

- 4 contratos PDF do BNDES convertidos para TXT (`data/contratos/`)
- Ontologia UFO de fundamentação criada: `UFO_Service_Contract_Ontology_v2.pl`

## Correções feitas durante execução

| Problema | Correção |
|----------|----------|
| gRPC timeout nas chamadas Gemini | `request_options={"timeout": 300}` em todas as chamadas |
| API key não configurada | `.env` com `GOOGLE_API_KEY` |
| Etapa 4 sendo pulada | Criado `ufo_onboarding_job.py` (não existia) |
| Etapa 6 sem bridge facts | Parser corrigido para reconhecer `clause(Id, Text)` além de `clause_of/2` + `clause_extracted_text/2` |
| Etapas 5 e 6 simplificadas demais | Reescritos completamente conforme notebooks |

## Auditoria: Notebooks vs Implementação

| Etapa | Fiel ao notebook? | Notas |
|-------|-------------------|-------|
| 1 — Onboarding | ✅ | Prompt de 10 regras, CONTINUE_MARKER, merge por overlap |
| 2 — Bootstrap | ✅ | Puro Python, extração de signatures |
| 3 — Guided | ✅ | Bootstrap + example few-shot |
| 4 — UFO | ✅ | ABox determinístico + LLM enrichment + inventário |
| 5 — Extração | ✅ (após reescrita) | Era regex trivial → Gemini + JSON Schema |
| 6 — Ponte | ✅ (após reescrita) | Era OWL/Turtle LLM → scoring lexical determinístico |

## Artefatos gerados (execução bem-sucedida, 4 contratos)

| Etapa | Arquivos | Tamanho total |
|-------|----------|---------------|
| 1 — Prolog base | 4 .pl (40K–145K cada) | ~295K |
| 2 — TBox | KOA_ontology_bootstrap.pl | 1.7K |
| 3 — Prolog guiado | 4 KOA_Contrato_*.pl (37K–59K) | ~177K |
| 4 — UFO grounding | 4 KOA_UFO_*.pl (46K–67K) | ~212K |
| 5 — Extração semântica | .json (9.3K) + .yml (7.3K) + .pl (6.7K) | ~23K |
| 6 — Ponte semântica | 4 KOA_semantic_ground_*.pl (29K–34K, ~235 bridge facts cada) | ~124K |

## Configuração técnica

- **LLM**: `gemini-2.0-flash-lite` via `google.generativeai`
- **API Key**: arquivo `.env` (não versionado)
- **Timeout gRPC**: 300s
- **Validação JSON**: `jsonschema.Draft202012Validator`
- **Python**: 3.11+

---
---

# Correções Anteriores ao Framework KOA

**Data:** 15 de novembro de 2025  
**Status:** ✅ Todas as correções aplicadas com sucesso

## Resumo das Correções

Foram identificados e corrigidos 7 problemas principais no framework KOA, alinhando a implementação com a documentação e os notebooks de referência.

---

## 1. ✅ SemanticRefinementAgent - Import Quebrado [CRÍTICO]

**Problema:** A classe `SemanticRefinementAgent` estava sendo importada no `__init__.py` mas não existia dentro do diretório `koa_framework/onboarding/`.

**Solução:** 
- Copiado o arquivo `/onboarding/semantic_refinement.py` para `/koa_framework/onboarding/semantic_refinement.py`
- Import agora funciona corretamente

**Arquivos modificados:**
- ✅ Criado: `koa_framework/onboarding/semantic_refinement.py`

---

## 2. ✅ Prompts Melhorados - OntologyGenerationAgent

**Problema:** Os prompts do framework estavam simplificados em relação aos notebooks originais, que incluíam mais estrutura e exemplos.

**Solução:**
- Atualizado `_build_prompt_rich()` com prompt completo do notebook POC
- Adicionados exemplos específicos de predicados Prolog
- Incluídas instruções detalhadas sobre entidades, atributos, relacionamentos e regras

**Arquivos modificados:**
- ✅ `koa_framework/onboarding/ontology_generation.py`

**Melhorias:**
```python
# ANTES: prompt genérico
"Based on the following contract text, generate a formal Prolog model..."

# DEPOIS: prompt estruturado com exemplos
"The model must be structured into **Facts** and **Rules**, using the following predicates:
-   For the contract: `contrato(contrato_ocs('...'), ...)`
-   For the parties: `bndes(nome('...'), tipo(...), cnpj(...))`
..."
```

---

## 3. ✅ Arquivo requirements.txt Criado

**Problema:** Não havia arquivo de dependências, dificultando instalação e setup.

**Solução:**
- Criado `requirements.txt` com todas as dependências identificadas nos notebooks
- Versões mínimas especificadas para compatibilidade

**Arquivos criados:**
- ✅ `requirements.txt`

**Dependências incluídas:**
- google-generativeai (Gemini API)
- langchain, langchain-openai, langchain-community
- pymupdf (extração PDF)
- chromadb (vector store)
- tiktoken (tokenização)
- pyswip (Prolog engine)

---

## 4. ✅ Módulo config/ Implementado

**Problema:** Módulo `config/` estava vazio, sem centralização de configurações.

**Solução:**
- Criado `config/settings.py` com classe `Settings`
- Centralizadas configurações de modelos LLM, API keys e constantes
- Adicionados métodos de validação de API keys

**Arquivos criados:**
- ✅ `koa_framework/config/__init__.py`
- ✅ `koa_framework/config/settings.py`

**Funcionalidades:**
```python
from koa_framework import settings

# Configurações centralizadas
settings.DEFAULT_MODEL  # "gemini-2.0-flash-lite"
settings.FLASH_MODEL    # "gemini-2.0-flash"

# Validação de API key
api_key = settings.validate_api_key()  # ValueError se não configurada
```

---

## 5. ✅ __init__.py Atualizado

**Problema:** Não exportava o módulo de configurações.

**Solução:**
- Adicionadas exportações de `Settings` e `settings`
- Interface pública agora inclui configurações

**Arquivos modificados:**
- ✅ `koa_framework/__init__.py`

**Nova API:**
```python
from koa_framework import settings, Settings  # ✅ Agora disponível
```

---

## 6. ✅ Prompts Melhorados - CompetencyBasedEnricher e SemanticRefinementAgent

**Problema:** Prompts muito genéricos sem instruções claras sobre como enriquecer/refinar ontologias.

**Solução:**

### CompetencyBasedEnricher:
- Adicionadas instruções passo-a-passo para enriquecimento
- Especificados tipos de predicados a criar (helper predicates, inference rules)
- Incluída organização com comentários

### SemanticRefinementAgent:
- Prompt alinhado com notebook POC
- Ênfase em integração semântica (não apenas append)
- Instruções para preservar consistência lógica

**Arquivos modificados:**
- ✅ `koa_framework/competency/enricher.py`
- ✅ `koa_framework/onboarding/semantic_refinement.py`

---

## 7. ✅ .gitignore Aprimorado

**Problema:** .gitignore básico sem proteção para arquivos temporários, IDEs e secrets.

**Solução:**
- Adicionadas regras para IDEs (.vscode, .idea)
- Proteção extra para secrets e API keys
- Regras para arquivos temporários e logs
- Comentários explicativos

**Arquivos modificados:**
- ✅ `.gitignore`

**Novas proteções:**
- IDE files (.vscode/, .idea/)
- Secrets (.env.local, secrets/, *.key)
- Logs e databases
- Arquivos temporários

---

## 8. ✅ BÔNUS: README do Framework Completamente Reescrito

**Melhorias:**
- Documentação completa de instalação
- Exemplos de uso para cada módulo
- Estrutura do framework explicada
- Configurações avançadas documentadas
- Referências aos notebooks originais

**Arquivos modificados:**
- ✅ `koa_framework/README.md`

---

## Testes de Verificação

Para verificar se tudo está funcionando:

```bash
# 1. Verificar imports
python -c "from koa_framework import *; print('✅ All imports working')"

# 2. Verificar settings
python -c "from koa_framework import settings; print(f'✅ Default model: {settings.DEFAULT_MODEL}')"

# 3. Instalar dependências
pip install -r requirements.txt
```

---

## Estrutura Final do Framework

```
koa_framework/
├── __init__.py                    ✅ Atualizado com config
├── README.md                      ✅ Completamente reescrito
├── config/                        ✅ Implementado
│   ├── __init__.py               ✅ Criado
│   └── settings.py               ✅ Criado
├── ingestion/
│   └── pdf_extractor.py          ✅ OK
├── onboarding/
│   ├── ontology_generation.py    ✅ Prompts melhorados
│   └── semantic_refinement.py    ✅ Criado + prompts melhorados
├── competency/
│   ├── questions.py              ✅ OK
│   └── enricher.py               ✅ Prompts melhorados
├── prolog/
│   ├── repository.py             ✅ OK
│   ├── engine.py                 ✅ OK
│   └── llm_assistant.py          ✅ OK
└── query/
    ├── intent_refinement.py      ✅ OK
    └── hybrid_engine.py          ✅ OK

Arquivos raiz:
├── requirements.txt              ✅ Criado
└── .gitignore                    ✅ Aprimorado
```

---

## Módulos NÃO Implementados (Conforme Solicitado)

Estes módulos foram deixados vazios/não implementados conforme requisito:

- ❌ `koa_framework/api/` - Não será implementado
- ❌ `koa_framework/datasources/` - Não será implementado

---

## Status: Pronto para Uso ✅

O framework agora está:
- ✅ Sem erros de import
- ✅ Alinhado com os notebooks de referência
- ✅ Com prompts otimizados
- ✅ Configurações centralizadas
- ✅ Bem documentado
- ✅ Com dependências especificadas
- ✅ Proteção adequada no .gitignore

Todos os problemas identificados foram corrigidos e o framework está pronto para uso!
