"""BNDES contract-domain condition specs.

Maps BNDES heuristic concept IDs (e.g. ``sensitive_information``) to a
4-tuple ``(condition_id, evidence_kind, primary_requirement, rationale)``
used by the framework's ``build_condition_spec`` helper.

Lives in the project layer (not the framework) so the framework stays
domain-agnostic. Pass this dict via the pipeline Box as
``box.artifacts['condition_map']`` when running the BNDES case.
"""

BNDES_CONDITION_MAP: dict[str, tuple[str, str, str, str]] = {
    "sensitive_information": (
        "requires_sensitive_information_evidence",
        "present",
        "Pelo menos uma evidencia deve indicar dados pessoais, sigilo, "
        "confidencialidade ou informacao sensivel.",
        "A prova deve mencionar confidencialidade, sigilo, dados pessoais, "
        "LGPD ou termos equivalentes.",
    ),
    "administrative_access": (
        "requires_privileged_access_evidence",
        "present",
        "Pelo menos uma evidencia deve indicar acesso administrativo, "
        "privilegiado ou elevado a recursos de TI.",
        "A prova deve mencionar administrador, acesso privilegiado, perfil "
        "elevado, VPN administrativa ou poderes equivalentes.",
    ),
    "subcontracting": (
        "requires_subcontracting_rule",
        "present",
        "Pelo menos uma evidencia deve mostrar se subcontratacao, cessao ou "
        "transferencia de execucao e permitida, vedada ou condicionada.",
        "A prova deve mencionar subcontratacao, cessao, transferencia, "
        "sucessao ou clausulas equivalentes.",
    ),
    "audit_rights": (
        "requires_audit_right",
        "present",
        "Pelo menos uma evidencia deve indicar auditoria, fiscalizacao, "
        "inspecao ou verificacao pelo contratante.",
        "A prova deve mencionar auditoria, fiscalizacao, inspecao, "
        "verificacao ou direito equivalente de controle.",
    ),
    "critical_process": (
        "requires_critical_process_support",
        "present",
        "Pelo menos uma evidencia deve indicar suporte a processo critico, "
        "sistema principal ou servico essencial.",
        "A prova deve mencionar servico critico, sistema principal, "
        "continuidade, producao ou dependencia operacional relevante.",
    ),
}
