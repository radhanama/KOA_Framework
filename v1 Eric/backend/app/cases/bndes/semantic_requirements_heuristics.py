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
        label="Sensitive Information",
        description="Sensitive, confidential, or business-critical data for BNDES.",
        keywords=("sensitive information", "confidential information", "confidentiality", "personal data", "lgpd"),
        default_questions=("Does the contract involve access to sensitive information or personal data?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="administrative_access",
        label="Administrative Access",
        description="Privileged or administrative access to IT resources.",
        keywords=("administrative access", "privileged access", "administrator", "admin"),
        default_questions=("Does the contract grant administrative or privileged access to IT resources?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="subcontracting",
        label="Subcontracting",
        description="Subcontracting, assignment, or transfer hypotheses related to the contract.",
        keywords=("subcontract", "subcontracting", "assignment", "transfer of execution"),
        default_questions=("Does the contract allow subcontracting or transfer of execution?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="audit_rights",
        label="Audit Rights",
        description="Audit, inspection, or verification rights held by BNDES.",
        keywords=("audit", "inspection", "oversight", "verification", "review"),
        default_questions=("Does the contract provide audit, inspection, or verification rights?",),
        intent="information_security",
    ),
    HeuristicConcept(
        concept_id="critical_process",
        label="Critical Process",
        description="Support for a critical process, core system, or essential service.",
        keywords=("critical process", "core system", "essential service", "critical service"),
        default_questions=("Does the contract support a critical process, core system, or essential service?",),
        intent="information_security",
    ),
)
