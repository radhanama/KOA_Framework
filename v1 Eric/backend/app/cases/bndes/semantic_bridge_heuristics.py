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
        topic_tags=("sensitive_information", "personal_data"),
        action_tags=("access", "process", "share"),
        aliases=("personal data", "sensitive information", "confidential information"),
    ),
    BridgeHeuristic(
        concept_id="administrative_access",
        topic_tags=("administrative_access",),
        action_tags=("administer", "operate", "configure"),
        aliases=("privileged access", "administrative credential", "administrator profile"),
    ),
    BridgeHeuristic(
        concept_id="subcontracting",
        topic_tags=("subcontracting",),
        action_tags=("subcontract", "assign"),
        aliases=("subcontracting", "subcontractor", "assignment"),
    ),
    BridgeHeuristic(
        concept_id="audit_rights",
        topic_tags=("audit_rights", "inspection"),
        action_tags=("audit", "inspect", "verify"),
        aliases=("audit right", "inspection right", "contractual verification"),
    ),
    BridgeHeuristic(
        concept_id="critical_process",
        topic_tags=("critical_process", "core_system"),
        action_tags=("support", "maintain"),
        aliases=("critical process", "core system", "essential service"),
    ),
)
