# Mudanças no KOA Framework - Nova Implementação

## Data: Fevereiro 2026

## 🔄 Principais Mudanças

### 1. Novo Fluxo de Processamento (6 Etapas)

**Antes (7 notebooks):**
1. Onboarding
2. Bootstrap
3. Onboarding Guiado
4. Unpacking Semântico
5. Ponte Semântica
6. GUI com Perguntas
7. Pipeline Completo

**Agora (6 notebooks):**
1. **KOA_Onboarding** - Extração inicial TXT → Prolog base
2. **KOA_Ontology_Bootstrapping** - Criação da TBox congelada
3. **KOA_Onboarding_from_Bootstrap** - Re-onboarding consistente
4. **KOA_Onboarding_from_UFO** ⭐ **NOVO** - Fundamentação ontológica UFO
5. **KOA_Semantic_Unpacking** - Extração de requisitos semânticos
6. **KOA_Semantic_Ground_Bootstrapping** - Ponte semântica

### 2. Introdução da Ontologia UFO

- **UFO (Unified Foundational Ontology)** para fundamentação ontológica
- Arquivo: `UFO_Service_Contract_Ontology_v2.pl`
- Conceitos UFO:
  - `legal_relation_instance/4`
  - `agent`, `plays_role/3`
  - `legal_moment` (duty_to_act, right_to_action, etc.)
  - Papéis: `service_customer_role`, `hired_service_provider_role`

### 3. Contratos Reais

**4 Contratos OCS do BNDES:**
- Contrato OCS 076/2023 - Plataforma de Integração (IBM)
- Contrato OCS 134/2023 - Daten
- Contrato OCS 136/2020 - Zoom Tecnologia (Service Desk)
- Contrato OCS 167/2023 - BTV notebooks Positivo

### 4. Ambiente de Execução

**Antes:** Local / VS Code
**Agora:** Google Colab + Google Drive
- API: Gemini (Google Generative AI)
- Modelo: `gemini-2.0-flash-lite`
- Requer: `GOOGLE_API_KEY`

### 5. Mudanças Técnicas Detalhadas

#### Notebook 1 - Onboarding
- Prompt mais estruturado com 10 regras STRICT
- Suporte a multi-part generation (até 6 chamadas sequenciais)
- Marcador `%% CONTINUE` para continuação
- Merge por overlap de linhas

#### Notebook 2 - Ontology Bootstrapping
- Vocabulário congelado:
  - `allowed_metadata_key/1`
  - `allowed_fact_type/1`
- TBox estrutural derivada de predicados
- Base IRI configurável

#### Notebook 3 - Onboarding from Bootstrap
- Usa bootstrap + exemplo para consistência
- Multi-part generation (2 partes default)
- Deduplicação de linhas
- Exclusão do arquivo origem usado como exemplo

#### Notebook 4 - Onboarding from UFO ⭐ **NOVO**
- **Maior mudança**: mapeamento para UFO
- ABox determinístico (regras fixas)
- Enrichment via LLM (cláusulas)
- Rastreio de fatos originais
- Correlações materializadas
- Inventário KOA de predicados

**Estrutura do output:**
```prolog
% 1. Ontologia base UFO (limpa)
% 2. ABox determinístico (UFO-only)
% 3. LLM enrichment (normativo + explicativo)
% 4. Rastreio (fatos originais do contrato)
% 5. Correlações (legal_relation_instance/4)
% 6. Inventário KOA
```

#### Notebook 5 - Semantic Unpacking
- Schema canônico JSON (JSON Schema Draft 2020-12)
- Chunking de texto (6000 chars, 300 overlap)
- Normalização com IDs estáveis (hash)
- Outputs:
  - `KOA_semantic_requirements_normalized.yml`
  - `KOA_semantic_requirements_normalized.pl`

#### Notebook 6 - Semantic Ground Bootstrapping
- Ponte semântica por matching lexical (tokens)
- Camada normativa:
  - `requirement/1`, `question_requires/2`
  - `satisfied/1`, `evidence_clause_for_requirement/5`
  - `derive_criticidade/1`, `justification/2`

### 6. Arquivos Gerados no Processo

```
data/contratos/
  ├── *.txt                                    # Contratos convertidos
  
data/modelos/
  ├── UFO_Service_Contract_Ontology_v2.pl     # Ontologia base UFO
  ├── KOA_ontology_bootstrap.pl                # TBox congelada
  ├── KOA_<contrato>.pl                        # Prolog base (etapa 1)
  ├── KOA_<contrato>_bootstrap.pl              # Prolog consistente (etapa 3)
  ├── KOA_UFO_<contrato>.pl                    # Prolog com UFO (etapa 4)
  ├── KOA_semantic_requirements_normalized.yml # Requisitos
  ├── KOA_semantic_requirements_normalized.pl  # Requisitos em Prolog
  └── KOA_semantic_ground.pl                   # Ponte semântica
```

### 7. Dependências Atualizadas

```python
# Google Generative AI (Gemini)
google-generativeai>=0.8.0

# YAML/JSON
pyyaml
jsonschema

# Existing
python-dotenv
rdflib
requests
```

### 8. Configuração Necessária

```bash
# Variável de ambiente obrigatória
export GOOGLE_API_KEY="sua-chave-aqui"
```

### 9. Mudanças na API

**Antes:**
```python
from koa_framework.pipelines import create_pipeline

pipeline = create_pipeline(
    input_dir="./data/contratos",
    output_dir="./data/modelos",
    competency_questions_file="./data/KOA_user_information_needs.txt",
    domain="contratos",
    language="pt-BR"
)
```

**Agora:**
```python
from koa_framework.pipelines.new_pipeline import KOANewPipeline

pipeline = KOANewPipeline(
    contracts_txt_dir="./data/contratos",
    output_dir="./data/modelos",
    requirements_txt_file="./data/KOA_user_information_needs.txt",
    ufo_ontology_file="./data/modelos/UFO_Service_Contract_Ontology_v2.pl",
    gemini_api_key=os.getenv("GOOGLE_API_KEY"),
    domain="contratos",
    language="pt"
)

# Executar pipeline completo (6 etapas)
results = pipeline.run_full_pipeline()
```

## 📋 Checklist de Implementação

- [x] Analisar novos notebooks
- [x] Identificar mudanças
- [x] Converter PDFs para TXT
- [x] Criar ontologia UFO
- [ ] Implementar novo pipeline
- [ ] Atualizar run_pipeline.py
- [ ] Criar testes
- [ ] Validar execução completa
- [ ] Atualizar documentação

## 🔧 Próximos Passos

1. Implementar `koa_framework/pipelines/new_pipeline.py`
2. Adaptar módulos existentes para nova estrutura
3. Criar scripts auxiliares para conversão PDF→TXT
4. Atualizar `instances/contracts/run_pipeline.py`
5. Criar notebook de exemplo adaptado
6. Documentar processo de migração
