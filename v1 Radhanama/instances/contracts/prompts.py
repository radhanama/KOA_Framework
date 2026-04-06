"""
Domain-Specific Prompts for Contracts Instance

These prompts are customized for the contracts domain and override
or extend the generic prompts from koa_framework.prompts.prompt_templates.
"""

# =============================================================================
# CONTRACTS-SPECIFIC: ONBOARDING
# =============================================================================

CONTRACTS_ONBOARDING_GENERATE = """You are a knowledge representation and Prolog expert specializing in contract analysis.
Based on the following contract text, generate a formal Prolog model.

Focus on extracting:
- Contract parties (contratante, contratada)
- Financial information (valor_total, forma_de_pagamento)
- Temporal data (data_inicio, data_fim, prazo_vigencia)
- Contract object and scope (objeto)
- Clauses and obligations (clausula_primeira, clausula_segunda, etc.)
- Compliance and legal aspects (LGPD, SLA, etc.)

The output should be **only the Prolog code**, without any additional explanatory text.

Contract text:
---
{content}
---

Prolog Model:
"""


# =============================================================================
# CONTRACTS-SPECIFIC: BOOTSTRAP-GUIDED GENERATION
# =============================================================================

CONTRACTS_BOOTSTRAP_GUIDED = """You are a knowledge representation and Prolog expert specializing in Brazilian public contracts.

Based on the contract ontology definition and the contract text, generate a formal Prolog model like the example given.

Important for Brazilian contracts:
- CNPJ format: XX.XXX.XXX/XXXX-XX
- Currency: R$ (Real)
- Dates: DD/MM/YYYY format
- Legal references: Lei 8.666/93, Lei 14.133/2021, LGPD
- Common terms: contratante, contratada, objeto, vigência, rescisão

The output should be **only the Prolog code**, without any additional explanatory text.

Ontology Definition:
---
{ontology_bootstrap}
---

Example Contract Model:
---
{model_example}
---

Contract Text:
---
{content}
---

Prolog Model:
"""


# =============================================================================
# CONTRACTS-SPECIFIC: SEMANTIC REQUIREMENTS
# =============================================================================

CONTRACTS_COMPETENCY_QUESTIONS = """PERGUNTAS DE COMPETÊNCIA - CONTRATOS

# Informações Básicas
1. Qual o valor total do contrato?
2. Qual a data de início do contrato?
3. Qual a data de término do contrato?
4. Qual o prazo de vigência do contrato?
5. Quem é o contratante?
6. Quem é a contratada?
7. Qual o CNPJ do contratante?
8. Qual o CNPJ da contratada?

# Objeto e Escopo
9. Qual o objeto do contrato?
10. Quais são os serviços contratados?
11. Quantas licenças são previstas?
12. O contrato inclui suporte técnico?

# Aspectos Financeiros
13. Qual a forma de pagamento?
14. Qual o modelo de cobrança?
15. Existem multas por atraso de pagamento?

# Obrigações e Responsabilidades
16. Quais são as obrigações da contratada?
17. Quais são as obrigações do contratante?
18. Quais são as penalidades previstas?

# Aspectos Legais e Compliance
19. O contrato está em conformidade com a LGPD?
20. O contrato possui cláusulas de rescisão?
21. Qual o prazo de rescisão?
22. O contrato prevê renovação?
23. Quais são as condições de renovação?

# SLA e Qualidade
24. Qual o SLA (Service Level Agreement) previsto?
25. Quais são os indicadores de qualidade?
26. Existem penalidades por descumprimento de SLA?

# Garantias e Seguros
27. O contrato exige garantias?
28. Qual o tipo de garantia exigida?
29. O contrato exige seguros?
30. Quais seguros são obrigatórios?
"""


CONTRACTS_SEMANTIC_DEFINITIONS = """
Domain: contratos
Language: pt-BR

Semantic Definitions:

- Contract Value (Valor do Contrato):
  Definition: Total financial amount of the contract, including all services and costs
  Prolog predicates: valor_total/1
  Constraints: Must be positive number, in Brazilian Reais (R$)

- Contract Party (Parte Contratual):
  Definition: Legal entity participating in the contract as contractor or contracted
  Prolog predicates: contratante/1, contratada/1, cnpj/2
  Constraints: Must have valid CNPJ

- Contract Period (Período Contratual):
  Definition: Time interval during which the contract is valid
  Prolog predicates: data_inicio/1, data_fim/1, prazo_vigencia/1
  Constraints: start_date < end_date

- Contract Object (Objeto):
  Definition: Main purpose and scope of services or products being contracted
  Prolog predicates: objeto/1, servicos/1
  Constraints: Clear description of deliverables

- Payment Terms (Condições de Pagamento):
  Definition: How and when payments are made
  Prolog predicates: forma_de_pagamento/1, modelo_cobranca/1
  Constraints: Must specify method and schedule

- Service Level Agreement (SLA):
  Definition: Commitments about service quality, availability, and performance
  Prolog predicates: sla/1, indicadores_qualidade/1
  Constraints: Measurable metrics

- LGPD Compliance (Conformidade LGPD):
  Definition: Compliance with Brazilian General Data Protection Law
  Prolog predicates: lgpd_compliance/1, dados_pessoais/1
  Constraints: Must address data protection requirements

- Contract Clauses (Cláusulas):
  Definition: Specific terms and conditions of the contract
  Prolog predicates: clausula_primeira/1, clausula_segunda/1, etc.
  Constraints: Legally binding terms
"""


# =============================================================================
# CONTRACTS-SPECIFIC: SEMANTIC BRIDGE
# =============================================================================

CONTRACTS_BRIDGE_ENHANCEMENT = """
Additional instructions for contract domain:

When creating the semantic bridge, pay special attention to:

1. Financial Concepts:
   - Map valor_total, forma_de_pagamento, modelo_cobranca
   - Create :ContractValue, :PaymentTerms classes

2. Temporal Concepts:
   - Map data_inicio, data_fim, prazo_vigencia
   - Create :ContractPeriod, :ContractValidity classes

3. Legal Entities:
   - Map contratante, contratada, cnpj
   - Create :ContractParty, :LegalEntity classes

4. Compliance:
   - Map LGPD-related predicates
   - Create :ComplianceRequirement, :DataProtection classes

5. Service Level:
   - Map SLA-related predicates
   - Create :ServiceLevel, :QualityMetric classes

6. Brazilian Context:
   - Reference Lei 8.666/93, Lei 14.133/2021
   - Handle Brazilian date/currency formats
   - Consider public sector requirements
"""


# =============================================================================
# CONTRACTS-SPECIFIC: QUERY REFINEMENT
# =============================================================================

CONTRACTS_QUERY_CONTEXT = """
Contract Domain Context:

This knowledge base contains information about Brazilian public contracts, including:
- Contract parties and their CNPJs
- Financial terms and payment schedules
- Service level agreements (SLAs)
- LGPD compliance requirements
- Contract clauses and obligations
- Temporal validity periods

When answering questions:
- Be precise about monetary values (use R$)
- Respect Brazilian date formats (DD/MM/YYYY)
- Consider legal compliance (LGPD, Lei 8.666/93, Lei 14.133/2021)
- Distinguish between contratante (contractor) and contratada (contracted party)
"""


CONTRACTS_CLARIFICATION_EXAMPLES = """
Examples of questions that need clarification:

1. "Qual o valor?" → Needs clarification
   Better question: "Qual o valor total do contrato 048/2022?"

2. "Quando começa?" → Needs clarification
   Better question: "Qual a data de início do contrato de ETL?"

3. "Quem é o responsável?" → Needs clarification
   Better question: "Quem é a contratada no contrato 195/2022?"

4. "Tem SLA?" → Can be answered if contract is clear from context
   Answer: "Sim, o contrato prevê SLA de 99.9% de disponibilidade"
"""


# =============================================================================
# Helper function to customize prompts
# =============================================================================

def get_contracts_prompt(stage: str, **kwargs) -> str:
    """
    Get domain-specific prompt for contracts.
    
    Args:
        stage: Pipeline stage (onboarding, bootstrap_guided, etc.)
        **kwargs: Template variables
    
    Returns:
        Formatted prompt string
    """
    prompts = {
        'onboarding': CONTRACTS_ONBOARDING_GENERATE,
        'bootstrap_guided': CONTRACTS_BOOTSTRAP_GUIDED,
    }
    
    prompt_template = prompts.get(stage)
    if not prompt_template:
        raise ValueError(f"Unknown stage: {stage}")
    
    return prompt_template.format(**kwargs)
