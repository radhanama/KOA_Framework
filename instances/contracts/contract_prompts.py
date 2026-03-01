"""
Contract-specific prompt templates for the KOA Framework.

These are domain-specific prompts for legal contract analysis.
They are injected into the generic OntologyGenerationAgent and
HybridEngine via configuration.
"""

from koa_framework.pipelines.gemini_onboarding import CONTINUE_MARKER

# ── Onboarding prompt for legal contracts ────────────────────────────────

CONTRACT_ONBOARDING_PROMPT = f"""
You are a Knowledge Representation expert specializing in Legal Ontologies and Prolog.
Analyze the contract text provided and extract facts into a formal Prolog model.

STRICT RULES:
1. Language: Use Portuguese for all strings, identifiers, and atom values extracted from the contract.
2. Clause-Centric Structure (MANDATORY):
  - Every fact or rule about the contract terms MUST be explicitly associated with a contract clause.
  - Each clause MUST be represented by a normalized clause identifier in Prolog.
  - Group predicates by clause.
3. Clause Naming:
  - Derive clause identifiers from the clause titles in the contract.
  - Normalize clause identifiers using lowercase, underscores, and ASCII characters only.
  - Example: "Cláusula Terceira – Prazo de Vigência" -> clausula_terceira_prazo_vigencia.
4. No Prose:
  - Return ONLY valid Prolog code.
  - Do NOT include markdown, code fences, explanations, or comments.
5. Cleaning and Syntax:
  - Enclose all string literals in single quotes.
  - Escape or normalize special characters to ensure valid Prolog syntax.
  - Ensure predicates are syntactically complete and end with a period (.).
6. Completeness:
  - Do not omit clauses present in the contract.
  - If a clause contains multiple obligations, conditions, or values, represent each as a separate predicate under the same clause identifier.
7. Mandatory Clause Schema:
  - For each clause, define: clause(clause_id, clause_title).
  - All clause-related facts MUST reference the corresponding clause_id as their first argument.
8. Contract Metadata (Global Facts):
  - Extract all basic contract identification data present at the beginning of the text
    (e.g., contract number, OCS number, SAP number, parties, dates, object).
  - Represent these data as global Prolog facts.
  - These facts MUST NOT be associated with any clause identifier.
9. Mandatory Contract Metadata Schema:
  - Define: contract(contract_id).
  - Represent identification data using: contract_metadata(contract_id, key, value).
  - Use normalized keys in lowercase with underscores.
10. Output Limit Handling:
  - Only if you cannot finish the full Prolog model due to output limits, end your response with the single line: {{continue_marker}}
  - Otherwise, do NOT output {{continue_marker}}.

Text to analyze:
---
{{content}}
---

Prolog Model:
"""


# ── Keyword map for contract hybrid queries ──────────────────────────────

CONTRACT_KEYWORD_MAP = {
    "valor": ["valor_total", "valor_estimado"],
    "data de início": ["data_inicio"],
    "data de inicio": ["data_inicio"],
    "data de término": ["data_fim"],
    "data de termino": ["data_fim"],
    "prazo": ["prazo_vigencia"],
    "vigência": ["prazo_vigencia"],
    "vigencia": ["prazo_vigencia"],
    "contratante": ["contratante"],
    "contratada": ["contratada"],
    "cnpj": ["cnpj"],
    "objeto": ["objeto"],
    "pagamento": ["forma_de_pagamento", "modelo_cobranca"],
}


# ── Intent synonyms for contract semantic bridge ────────────────────────

CONTRACT_INTENT_SYNONYMS = {
    "lgpd": {"lgpd", "dados", "pessoais", "privacidade", "protecao", "tratamento", "controlador", "operador"},
    "seguranca_informacao": {"seguranca", "informacao", "sigilo", "confidencialidade", "cibernetico", "incidente"},
    "riscos": {"risco", "riscos", "mitigacao", "controles", "contingencia"},
    "valor": {"valor", "preco", "pagamento", "remuneracao", "reajuste"},
    "prazo": {"prazo", "vigencia", "renovacao", "inicio", "termino", "prorrogacao"},
    "sla": {"sla", "nivel", "servico", "indicador", "desempenho", "qualidade"},
    "penalidade": {"penalidade", "multa", "sancao", "inadimplemento", "infração"},
    "garantia": {"garantia", "seguro", "caucao", "fianca"},
    "rescisao": {"rescisao", "extincao", "denuncia", "distrato"},
    "objeto": {"objeto", "escopo", "servicos", "contratacao"},
    "obrigacao": {"obrigacao", "responsabilidade", "dever", "contratada", "contratante"},
}
