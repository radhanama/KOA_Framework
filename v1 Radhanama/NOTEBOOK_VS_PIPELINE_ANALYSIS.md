# Análise: Arquivos Gerados - Notebooks vs Pipeline

## 📊 Comparação Completa

### Notebook 1: KOA Onboarding

**Arquivos Esperados:**
- `KOA_{stem}_base_ontology.pl` - Ontologia base de cada documento
- `KOA_{stem}_final_ontology.pl` - Ontologia refinada com requisitos semânticos
- `KOA_semantic_requirements.pl` - Requisitos semânticos (Prolog)

**Pipeline Atual Gera:**
- ✅ `{stem}_ontology.pl` - Equivalente à ontologia base (1 por documento)
- ❌ `KOA_{stem}_final_ontology.pl` - NÃO gera versão "final" refinada
- ❌ `KOA_semantic_requirements.pl` - NÃO gera (usa TXT/YAML)

**Status:** ⚠️ PARCIALMENTE DIFERENTE
- Pipeline simplificado gera apenas 1 arquivo por documento
- Não há distinção entre "base" e "final"
- Requisitos semânticos vêm de arquivo TXT externo

---

### Notebook 2: KOA Ontology Bootstrapping

**Arquivos Esperados:**
- `KOA_ontology_bootstrap.ttl` - Schema OWL/Turtle extraído do Prolog

**Pipeline Atual Gera:**
- ✅ `koa_ontology_bootstrap.ttl` - Bootstrap em Turtle

**Status:** ✅ CORRETO
- Nome levemente diferente (koa vs KOA)
- Conteúdo e propósito idênticos

---

### Notebook 3: KOA Onboarding from Bootstrap

**Arquivos Esperados:**
- `KOA_{stem}_base_ontology.pl` - Ontologia guiada pelo bootstrap

**Pipeline Atual Gera:**
- ✅ `{stem}_ontology.pl` - Ontologia gerada na etapa 3 (bootstrap-guided)

**Status:** ✅ CORRETO
- Nomenclatura diferente mas função idêntica
- Pipeline sobrescreve arquivos da etapa 1 (comportamento correto)

---

### Notebook 4: KOA Semantic Unpacking

**Arquivos Esperados:**
- `KOA_semantic_requirements.yml` - Perguntas de competência estruturadas em YAML

**Pipeline Atual Gera:**
- ✅ `koa_semantic_requirements.yml` - YAML com perguntas

**Status:** ✅ CORRETO
- Nome levemente diferente (koa vs KOA)
- Formato e estrutura corretos

---

### Notebook 5: KOA Semantic Bridge Bootstrapping

**Arquivos Esperados:**
- `KOA_semantic_integration.ttl` - Ponte semântica OWL/Turtle

**Pipeline Atual Gera:**
- ✅ `KOA_semantic_bridge.ttl` - Ponte semântica

**Status:** ✅ CORRETO
- Nome diferente ("bridge" vs "integration")
- Função e formato idênticos

---

### Notebook 6: KOA GUI with Clarification Questions

**Arquivos Esperados:**
- Nenhum arquivo persistido (apenas interface interativa)

**Pipeline Atual Gera:**
- Nenhum arquivo adicional (correto)
- Apenas inicializa Query Engine em memória

**Status:** ✅ CORRETO

---

## 📁 Resumo de Arquivos Gerados

### Pipeline Atual (12 arquivos):

```
data/modelos/
├── 048_2022_ETL_ontology.pl                    # Etapa 1+3
├── 195_2022_SQL_SERVER_ontology.pl             # Etapa 1+3
├── 225_2024_AWS_ontology.pl                    # Etapa 1+3
├── 278_2023_ORACLE_ontology.pl                 # Etapa 1+3
├── contrato_048_2022_ETL_ontology.pl           # Etapa 1+3
├── contrato_195_2022_SQL_SERVER_ontology.pl    # Etapa 1+3
├── contrato_225_2024_AWS_ontology.pl           # Etapa 1+3
├── contrato_278_2023_ORACLE_ontology.pl        # Etapa 1+3
├── koa_ontology_bootstrap.ttl                  # Etapa 2 ✅
├── koa_semantic_requirements.yml               # Etapa 4 ✅
└── KOA_semantic_bridge.ttl                     # Etapa 5 ✅
```

### Notebooks Esperavam (estrutura diferente):

```
data/modelos/
├── KOA_{stem}_base_ontology.pl      # Etapa 1 (base)
├── KOA_{stem}_final_ontology.pl     # Etapa 1 (refinada)
├── KOA_semantic_requirements.pl     # Prolog (não YAML)
├── KOA_ontology_bootstrap.ttl       # Etapa 2 ✅
├── KOA_{stem}_base_ontology.pl      # Etapa 3 (sobrescreve)
├── KOA_semantic_requirements.yml    # Etapa 4 ✅
└── KOA_semantic_integration.ttl     # Etapa 5 (nome diferente)
```

---

## 🔍 Principais Diferenças

### 1. Nomenclatura de Arquivos ⚠️

| Notebook | Pipeline | Status |
|----------|----------|--------|
| `KOA_{stem}_base_ontology.pl` | `{stem}_ontology.pl` | ✅ OK (mais simples) |
| `KOA_ontology_bootstrap.ttl` | `koa_ontology_bootstrap.ttl` | ✅ OK (lowercase) |
| `KOA_semantic_integration.ttl` | `KOA_semantic_bridge.ttl` | ✅ OK (nome diferente) |

### 2. Arquivos Não Gerados ❌

O pipeline NÃO gera:
- `KOA_{stem}_final_ontology.pl` - Versão "final" refinada
- `KOA_semantic_requirements.pl` - Requisitos em Prolog

**Razão:** Pipeline simplificado não faz refinamento duplo (base → final).

### 3. Duplicação de Arquivos ⚠️

O pipeline gera **8 arquivos .pl** para **4 contratos** porque:
- Etapa 1 (Onboarding): Gera `{stem}_ontology.pl`
- Etapa 3 (Bootstrap-Guided): **Deveria sobrescrever** mas está criando novos

**Problema Identificado:** Nomes de arquivo inconsistentes!
- Entrada: `048_2022_ETL.txt` e `contrato_048_2022_ETL.txt`
- Saída: `048_2022_ETL_ontology.pl` e `contrato_048_2022_ETL_ontology.pl`

---

## ✅ Recomendações

### 1. Corrigir Duplicação de Arquivos 🔴 CRÍTICO

Os dados de exemplo estão duplicados:
```bash
data/contratos/
├── 048_2022_ETL.txt                # Original
├── contrato_048_2022_ETL.txt      # Duplicado!
```

**Solução:** Remover duplicatas ou padronizar nomes.

### 2. Nomenclatura - Decisão de Design ✅ OK

Manter nomenclatura atual do pipeline:
- ✅ `{stem}_ontology.pl` - Mais simples e direto
- ✅ `koa_*` - Lowercase consistente
- ✅ `KOA_semantic_bridge.ttl` - Nome descritivo

### 3. Arquivos "Final" - Decisão de Design ✅ OK

**NÃO precisa gerar** `KOA_{stem}_final_ontology.pl` porque:
- Pipeline já refina na Etapa 3 (Bootstrap-Guided)
- Seria redundante ter base + final
- Arquitetura simplificada é mais eficiente

### 4. Requisitos Semânticos - Formato ✅ OK

Pipeline usa **YAML** ao invés de Prolog:
- ✅ YAML é mais legível
- ✅ Mais fácil de editar manualmente
- ✅ Melhor para interoperabilidade

---

## 🎯 Conclusão

### Status Geral: ✅ ARQUITETURA CORRETA

O pipeline está **funcionalmente correto** mas com pequenas diferenças:

1. **Nomenclatura diferente** - OK, decisão de design válida
2. **Sem arquivo "final"** - OK, redundante com bootstrap-guided
3. **YAML ao invés de Prolog** - OK, melhor formato
4. **⚠️ PROBLEMA: Duplicação de contratos** - PRECISA CORRIGIR

### Ações Necessárias:

1. 🔴 **CRÍTICO:** Corrigir duplicação em `sample_data/`
   - Remover prefixo "contrato_" dos arquivos duplicados
   - OU atualizar `create_sample_data()` para não duplicar

2. ✅ **OPCIONAL:** Padronizar case (KOA vs koa)
   - Manter consistência (sugestão: lowercase para tudo)

3. ✅ **DOCUMENTAR:** Diferenças intencionais
   - Atualizar README explicando nomenclatura
   - Adicionar mapeamento notebook → pipeline

---

## 📊 Comparação Visual

### Notebooks (6 etapas, ~15 arquivos):
```
Notebook 1 → base.pl + final.pl (2 por doc)
Notebook 2 → bootstrap.ttl (1 total)
Notebook 3 → base.pl (sobrescreve, 1 por doc)
Notebook 4 → requirements.yml (1 total)
Notebook 5 → integration.ttl (1 total)
Notebook 6 → (apenas runtime)
```

### Pipeline (6 jobs, ~12 arquivos):
```
Job 1 → ontology.pl (1 por doc)
Job 2 → bootstrap.ttl (1 total)
Job 3 → ontology.pl (sobrescreve, 1 por doc)
Job 4 → requirements.yml (1 total)
Job 5 → bridge.ttl (1 total)
Job 6 → (apenas runtime)
```

**Resultado:** Pipeline é **mais eficiente** (menos arquivos redundantes) ✅
