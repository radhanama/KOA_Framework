from dataclasses import dataclass


@dataclass(frozen=True)
class BridgeHeuristic:
    concept_id: str
    topic_tags: tuple[str, ...]
    action_tags: tuple[str, ...]
    aliases: tuple[str, ...]


BNDES_BRIDGE_HEURISTICS: tuple[BridgeHeuristic, ...] = (
    BridgeHeuristic(
        concept_id="sensitive_information",
        topic_tags=("sensitive_information", "personal_data", "dados_pessoais", "sigilo"),
        action_tags=("access", "process", "share", "acesso", "compartilhar", "tratar"),
        aliases=(
            "personal data",
            "sensitive information",
            "confidential information",
            "dados pessoais",
            "dados sensiveis",
            "informacao sigilosa",
            "confidencialidade",
            "sigilo",
        ),
    ),
    BridgeHeuristic(
        concept_id="administrative_access",
        topic_tags=("administrative_access", "acesso_administrativo", "acesso_privilegiado"),
        action_tags=("administer", "operate", "configure", "administrar", "operar", "configurar"),
        aliases=(
            "privileged access",
            "administrative credential",
            "administrator profile",
            "acesso administrativo",
            "acesso privilegiado",
            "perfil administrador",
            "acesso remoto",
            "recursos de ti",
            "vpn",
        ),
    ),
    BridgeHeuristic(
        concept_id="subcontracting",
        topic_tags=("subcontracting", "subcontratacao"),
        action_tags=("subcontract", "assign", "subcontratar", "ceder", "transferir"),
        aliases=("subcontracting", "subcontractor", "assignment", "subcontratacao", "subcontratado", "cessao"),
    ),
    BridgeHeuristic(
        concept_id="audit_rights",
        topic_tags=("audit_rights", "inspection", "auditoria", "fiscalizacao"),
        action_tags=("audit", "inspect", "verify", "auditar", "inspecionar", "verificar"),
        aliases=("audit right", "inspection right", "contractual verification", "auditoria", "fiscalizacao", "direito de auditoria"),
    ),
    BridgeHeuristic(
        concept_id="critical_process",
        topic_tags=("critical_process", "core_system", "processo_critico", "sistema_principal"),
        action_tags=("support", "maintain", "suportar", "manter", "operar"),
        aliases=("critical process", "core system", "essential service", "processo critico", "sistema principal", "sistemas principais", "ativos de ti", "servico critico", "ambiente de producao"),
    ),
)
