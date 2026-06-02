from dataclasses import dataclass


@dataclass(frozen=True)
class HeuristicConcept:
    concept_id: str
    label: str
    description: str
    keywords: tuple[str, ...]
    default_questions: tuple[str, ...]
    intent: str


BNDES_HEURISTIC_CONCEPTS: tuple[HeuristicConcept, ...] = (
    HeuristicConcept(
        concept_id="sensitive_information",
        label="Informação sensível",
        description="Dados sensíveis, confidenciais ou críticos para o negócio do BNDES.",
        keywords=(
            "sensitive information",
            "confidential information",
            "confidentiality",
            "personal data",
            "lgpd",
            "dados pessoais",
            "dados pessoais sensiveis",
            "dados sensiveis",
            "informacoes sensiveis",
            "informacao sensivel",
            "informacoes sigilosas",
            "informacao sigilosa",
            "sigilo",
            "confidencialidade",
            "dados financeiros",
        ),
        default_questions=("O contrato envolve acesso a informação sensível ou dados pessoais?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="administrative_access",
        label="Acesso administrativo",
        description="Acesso privilegiado ou administrativo a recursos de TI.",
        keywords=(
            "administrative access",
            "privileged access",
            "administrator",
            "admin",
            "acesso administrativo",
            "acesso privilegiado",
            "perfil administrador",
            "credencial administrativa",
            "credencial privilegiada",
            "vpn",
            "acesso remoto",
            "recursos de ti",
        ),
        default_questions=("O contrato concede acesso administrativo ou privilegiado a recursos de TI?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="subcontracting",
        label="Subcontratação",
        description="Hipóteses de subcontratação, cessão ou transferência de execução relacionadas ao contrato.",
        keywords=(
            "subcontract",
            "subcontracting",
            "assignment",
            "transfer of execution",
            "subcontratacao",
            "subcontratar",
            "subcontratado",
            "cessao",
            "ceder",
            "transferencia de execucao",
            "transferencia",
        ),
        default_questions=("O contrato permite subcontratação, cessão ou transferência de execução?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="audit_rights",
        label="Direito de auditoria",
        description="Direitos de auditoria, fiscalização, inspeção ou verificação do BNDES.",
        keywords=(
            "audit",
            "inspection",
            "oversight",
            "verification",
            "review",
            "auditoria",
            "inspecao",
            "fiscalizacao",
            "verificacao",
            "vistoria",
            "direito de auditoria",
        ),
        default_questions=("O contrato prevê direito de auditoria, fiscalização, inspeção ou verificação pelo BNDES?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="critical_process",
        label="Processo crítico",
        description="Suporte a processo crítico, sistema principal ou serviço essencial.",
        keywords=(
            "critical process",
            "core system",
            "essential service",
            "critical service",
            "processo critico",
            "servico critico",
            "sistema critico",
            "sistema principal",
            "sistemas principais",
            "ativos de ti",
            "ambiente de producao",
            "producao",
            "continuidade",
            "processo essencial",
        ),
        default_questions=("O contrato apoia processo crítico, sistema principal ou serviço essencial?",),
        intent="information_security",
    ),
)
