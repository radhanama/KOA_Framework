"""Populate a v2 ``PipelineBox`` with BNDES contract-domain defaults.

Mirrors the QuemPUC ``populate_box_with_academic_case`` pattern: the
framework owns no case-specific knowledge — the project layer installs
this populate via ``PipelineBox.add_post_init_hook``.
"""
from __future__ import annotations

from koa.shared.cases.bndes.semantic_requirements_heuristics import (
    BNDES_HEURISTIC_CONCEPTS,
)
from koa.shared.cases.bndes.semantic_bridge_heuristics import (
    BNDES_BRIDGE_HEURISTICS,
)
from koa.shared.cases.bndes.condition_specs import BNDES_CONDITION_MAP
from koa.shared.cases.bndes.decision_profile import SECURITY_PROFILE


# ── Labels and goal text (Portuguese, BNDES-flavoured) ────────────────────
BNDES_CASE_CUSTOMER_LABEL = "BNDES"
BNDES_CASE_CORPUS_LABEL = "Corpus contratual do BNDES"

BNDES_PRIMARY_DECISION_GOAL = (
    "Classificar contratos do BNDES pela criticidade cibernética e justificar "
    "a decisão com evidência rastreável até cláusulas dos contratos."
)
BNDES_DECISION_SCOPE = (
    "Análise contratual BNDES com evidência rastreável, grounding formal e "
    "saída orientada a decisão (classificação de criticidade cibernética)."
)
BNDES_DEFAULT_USER_NEED = (
    "Identificar contratos do BNDES com alta criticidade cibernética e "
    "fundamentar a classificação com evidências contratuais."
)

# ── Final-KB header lines ─────────────────────────────────────────────────
BNDES_FINAL_KB_HEADER_LINES: tuple[str, ...] = (
    "% ============================================",
    "% KOA CONTRACT KNOWLEDGE BASE — BNDES",
    "% Domain: cybersecurity-relevant contract analysis",
    "% ============================================",
)

BNDES_DOMAIN = "bndes_information_security"
BNDES_LANGUAGE = "pt"

# ── Vocabulary stopwords for the contract domain ─────────────────────────
# These are the Portuguese/English contract terms that were previously
# hardcoded as GENERIC_EVIDENCE_TERMS / GENERIC_TERMS in the framework.
BNDES_EVIDENCE_STOPWORDS: frozenset[str] = frozenset({
    "contract", "contracts", "service", "services", "information", "security",
    "contractual", "contrato", "contratos", "contratada", "contratado",
    "contratante", "contratacao", "servico", "servicos", "prestador",
    "fornecedor", "banco", "obrigacoes", "obrigacao", "disposicoes",
    "finais", "penalidades", "gestao", "execucao", "fornecimento",
    "verificar", "acesso", "dados",
    "havera", "envolve", "parte", "partes", "direito", "recursos",
    "previsao", "prestado", "indicar", "confirmar",
    "data", "system", "resources", "critical", "process", "access",
})

# Clause-title markers that should NOT receive the same weight as titled
# sections (boilerplate). Empty out the corpus-specific contributions.
BNDES_CLAUSE_TITLE_MARKERS: tuple[str, ...] = (
    "vigencia", "pagamento", "equilibrio", "economico", "financeiro",
    "preco", "preços", "reajuste", "obrigacoes", "disposicoes finais",
    "penalidades",
)

# Map criterion predicate → terms the SemanticRulesBuilder grades evidence on.
BNDES_CONDITION_TERM_MAP: dict[str, list[str]] = {
    "requires_sensitive_information_evidence": [
        "confidentiality", "confidential", "personal data", "sensitive data",
        "lgpd", "sigilo", "confidencialidade", "dados pessoais",
        "dados sensiveis", "informacao sigilosa", "informacoes sigilosas",
    ],
    "requires_privileged_access_evidence": [
        "administrator", "administrative access", "privileged access",
        "vpn", "remote access", "credential",
        "acesso administrativo", "acesso privilegiado", "credencial",
        "perfil administrador", "acesso remoto",
    ],
    "requires_audit_right": [
        "audit", "inspection", "verification", "oversight",
        "fiscalizacao", "auditoria", "inspecao", "verificacao",
        "direito de auditoria",
    ],
    "requires_subcontracting_rule": [
        "subcontracting", "subcontractor", "assignment", "cession",
        "cessao", "subcontratacao", "subcontratar", "subcontratado",
        "transferencia",
    ],
    "requires_critical_process_support": [
        "critical service", "core system", "production environment",
        "continuity", "mission critical",
        "processo critico", "servico critico", "sistema principal",
        "ambiente de producao", "continuidade",
    ],
}

# Entity ids the SemanticRulesBuilder treats as generic stand-ins.
BNDES_EXCLUDED_ENTITY_IDS: tuple[str, ...] = (
    "entity_contract_corpus",
    "entity_provider",
    "entity_customer_bndes",
)


def populate_box_with_bndes_case(box) -> None:
    """Install BNDES contract-domain defaults onto a freshly-built Box.

    Registered as a ``PipelineBox`` post-init hook at project import time.
    Uses ``setdefault`` so any runner-provided value wins.
    """
    box.artifacts.setdefault("heuristic_concepts", BNDES_HEURISTIC_CONCEPTS)
    box.artifacts.setdefault("bridge_heuristics", BNDES_BRIDGE_HEURISTICS)
    box.artifacts.setdefault("condition_map", BNDES_CONDITION_MAP)
    box.artifacts.setdefault("condition_term_map", BNDES_CONDITION_TERM_MAP)
    box.artifacts.setdefault("case_customer_label", BNDES_CASE_CUSTOMER_LABEL)
    box.artifacts.setdefault("case_corpus_label", BNDES_CASE_CORPUS_LABEL)
    box.artifacts.setdefault("primary_decision_goal", BNDES_PRIMARY_DECISION_GOAL)
    box.artifacts.setdefault("decision_scope", BNDES_DECISION_SCOPE)
    box.artifacts.setdefault("generic_terms", BNDES_EVIDENCE_STOPWORDS)
    box.artifacts.setdefault("evidence_stopwords", BNDES_EVIDENCE_STOPWORDS)
    box.artifacts.setdefault("clause_title_markers", BNDES_CLAUSE_TITLE_MARKERS)
    box.artifacts.setdefault("excluded_entity_ids", BNDES_EXCLUDED_ENTITY_IDS)
    # Decision axis (KOA Step 7): cybersecurity criticality. The framework's
    # select_profile() reads this off the Box; without it, it would fall back
    # to the generic adherence profile.
    box.artifacts.setdefault("decision_profile", SECURITY_PROFILE)
