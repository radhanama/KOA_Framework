"""Static helpers for the generate_decision_logic feature."""
from __future__ import annotations

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_decision_logic.schemas import (
    DecisionLogicConstraintArtifact,
    DecisionRuleArtifact,
    GenerateDecisionLogicJobResponse,
)


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "generate_decision_logic")


def get_job(job_id: str) -> GenerateDecisionLogicJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateDecisionLogicJobResponse.model_validate(data)
    for filename in ("decision_logic.json", "job.json"):
        payload = read_json(JOBS_DIR / job_id / filename, default=None)
        if payload is None:
            continue
        try:
            return GenerateDecisionLogicJobResponse.model_validate(payload)
        except Exception:
            from datetime import datetime, timezone
            return GenerateDecisionLogicJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                session_id=payload.get("session_id", ""),
                user_intent_job_id=payload.get("user_intent_job_id", ""),
                base_ontology_id=payload.get("base_ontology_id"),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str((JOBS_DIR / job_id).resolve()),
                decision_logic_path=str(JOBS_DIR / job_id / "decision_logic.json"),
                concept_count=len(payload.get("concepts", [])),
                criterion_count=len(payload.get("decision_criteria", [])),
                rule_count=len(payload.get("decision_rules", [])),
                decision_logic_summary="",
                concepts=payload.get("concepts", []),
                entities=payload.get("entities", []),
                relations=payload.get("relations", []),
                constraints=payload.get("constraints", []),
                decision_criteria=payload.get("decision_criteria", []),
                decision_rules=payload.get("decision_rules", []),
                notes=payload.get("notes", []),
            )
    return None


def build_rules(
    constraints: list[DecisionLogicConstraintArtifact],
    *,
    explicit_policies: list[str],
) -> list[DecisionRuleArtifact]:
    from app.factories import get_domain_policy_service
    domain_policy_service = get_domain_policy_service()

    rules: list[DecisionRuleArtifact] = [
        DecisionRuleArtifact(
            rule_id=f"rule_{constraint.constraint_id}",
            label=f"Regra de evidencia para {constraint.constraint_id}",
            rule_type="evidence_rule",
            if_all_of=[constraint.constraint_id],
            then_outcome=f"criterion_can_be_grounded:{constraint.constraint_id}",
            rationale=constraint.truth_requirement,
        )
        for constraint in constraints
    ]

    for item in domain_policy_service.DEFAULT_ITEMS:
        rules.append(
            DecisionRuleArtifact(
                rule_id=f"policy_{item.policy_key}",
                label=item.label,
                rule_type="policy_rule",
                if_any_of=[item.policy_key],
                then_outcome=item.selected_option,
                rationale=item.formal_rule,
            )
        )

    threshold_item = next(
        (item for item in domain_policy_service.DEFAULT_ITEMS if item.policy_key == "criticality_high_threshold"),
        None,
    )
    if threshold_item is not None:
        rules.append(
            DecisionRuleArtifact(
                rule_id="rule_rank_criticality_alternatives",
                label="Regra de ordenacao das alternativas de criticidade",
                rule_type="aggregation_rule",
                if_any_of=["constraint_sensitive_information", "constraint_administrative_access", "constraint_critical_process"],
                then_outcome=f"rank_decision_list_using:{threshold_item.selected_option}",
                rationale=(
                    "A lista final de alternativas deve combinar os principais fatores de risco e a politica de threshold ativa."
                ),
            )
        )
    for index, policy in enumerate(explicit_policies, start=1):
        rules.append(
            DecisionRuleArtifact(
                rule_id=f"user_policy_rule_{index:02d}",
                label=f"Politica decisoria explicita {index:02d}",
                rule_type="user_policy_rule",
                if_any_of=[f"user_policy_{index:02d}"],
                then_outcome="apply_explicit_decision_policy",
                rationale=policy,
            )
        )
    return rules


def build_summary(*, criterion_count: int, rule_count: int) -> str:
    return (
        f"A decision logic consolidou {criterion_count} criterio(s) decisorio(s) "
        f"e {rule_count} regra(s) explicitas antes do ranking final das alternativas."
    )
