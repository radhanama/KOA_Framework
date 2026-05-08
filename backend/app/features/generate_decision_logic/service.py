from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.core.text_utils import slugify
from app.features.domain_policy.service import DomainPolicyService
from app.features.extract_user_intent.service import ExtractUserIntentService
from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_decision_logic.schemas import (
    DecisionCriterionArtifact,
    DecisionLogicConceptArtifact,
    DecisionLogicConstraintArtifact,
    DecisionLogicEntityArtifact,
    DecisionLogicRelationArtifact,
    DecisionRuleArtifact,
    GenerateDecisionLogicJobResponse,
    GenerateDecisionLogicRequest,
)
from app.workflows.koa.service_helpers import (
    build_condition_spec,
    build_focus_concepts,
    infer_question_intent,
    question_to_concepts,
)
from app.features.user_information_needs.service import UserInformationNeedsService


class GenerateDecisionLogicService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        extract_user_intent_service: ExtractUserIntentService,
        formal_ontology_service: FormalOntologyService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.extract_user_intent_service = extract_user_intent_service
        self.formal_ontology_service = formal_ontology_service
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_logic")

    def start_job(
        self,
        payload: GenerateDecisionLogicRequest,
    ) -> GenerateDecisionLogicJobResponse:
        session = self.user_information_needs_service.get_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")
        intent_job = self.extract_user_intent_service.get_job(payload.user_intent_job_id)
        if intent_job is None:
            raise ValueError(f"User intent job '{payload.user_intent_job_id}' was not found.")

        focus_concepts = build_focus_concepts(session.user_information_needs)
        concepts = [
            DecisionLogicConceptArtifact(
                concept_id=concept.concept_id,
                label=concept.label,
                description=concept.description,
                source="user_intent_and_domain_hotspot",
                confidence=0.8,
            )
            for concept in focus_concepts
        ]
        concept_index = {concept.concept_id: concept for concept in focus_concepts}

        entities = [
            DecisionLogicEntityArtifact(
                entity_id="entity_contract_corpus",
                label="Corpus contratual",
                entity_type="contract_corpus",
                source="uploaded_sources",
                mentions=["contratos enviados"],
            ),
            DecisionLogicEntityArtifact(
                entity_id="entity_bndes",
                label="BNDES",
                entity_type="organization",
                source="domain_case",
                mentions=["bndes"],
            ),
            DecisionLogicEntityArtifact(
                entity_id="entity_provider",
                label="Prestador ou contratado",
                entity_type="party",
                source="domain_case",
                mentions=["contratado", "prestador", "fornecedor"],
            ),
        ]
        relations = [
            DecisionLogicRelationArtifact(
                relation_id="rel_provider_serves_bndes",
                relation_type="provides_service_to",
                source_entity_id="entity_provider",
                target_entity_id="entity_bndes",
                rationale="A logica decisoria do caso assume um prestador que entrega servicos ou bens ao BNDES.",
            )
        ]
        constraints: list[DecisionLogicConstraintArtifact] = []
        for concept in focus_concepts:
            entity_id = f"entity_{concept.concept_id}"
            entities.append(
                DecisionLogicEntityArtifact(
                    entity_id=entity_id,
                    label=concept.label,
                    entity_type="semantic_target",
                    source="user_intent",
                    mentions=list(concept.keywords[:5]),
                    linked_concept_ids=[concept.concept_id],
                )
            )
            relations.append(
                DecisionLogicRelationArtifact(
                    relation_id=f"rel_contract_to_{concept.concept_id}",
                    relation_type="may_involve",
                    source_entity_id="entity_contract_corpus",
                    target_entity_id=entity_id,
                    rationale=f"A decisao precisa verificar se o corpus contratual envolve {concept.label.lower()}.",
                )
            )
            predicate, expected_value, truth_requirement, evidence_requirement = build_condition_spec(
                concept.concept_id,
                concept.label,
            )
            constraints.append(
                DecisionLogicConstraintArtifact(
                    constraint_id=f"constraint_{concept.concept_id}",
                    label=f"Condicao decisoria para {concept.label.lower()}",
                    predicate=predicate,
                    expected_value=expected_value,
                    truth_requirement=truth_requirement,
                    evidence_requirement=evidence_requirement,
                    linked_concept_ids=[concept.concept_id],
                )
            )

        decision_criteria: list[DecisionCriterionArtifact] = []
        for index, question in enumerate(intent_job.user_intent.explicit_questions):
            linked_concepts = question_to_concepts(question, focus_concepts)
            linked_concept_ids = [concept.concept_id for concept in linked_concepts]
            linked_constraint_ids = [
                f"constraint_{concept_id}"
                for concept_id in linked_concept_ids
                if concept_id in concept_index
            ]
            decision_criteria.append(
                DecisionCriterionArtifact(
                    criterion_id=f"decision_criterion_{index + 1:02d}",
                    label=f"Criterio decisorio {index + 1:02d}",
                    question=question,
                    linked_concept_ids=linked_concept_ids,
                    linked_constraint_ids=linked_constraint_ids,
                    decision_role=infer_question_intent(question),
                )
            )

        if not decision_criteria:
            for index, concept in enumerate(focus_concepts):
                fallback_question = (
                    concept.default_questions[0]
                    if concept.default_questions
                    else f"O caso envolve {concept.label.lower()}?"
                )
                decision_criteria.append(
                    DecisionCriterionArtifact(
                        criterion_id=f"decision_criterion_{index + 1:02d}",
                        label=f"Criterio decisorio {index + 1:02d}",
                        question=fallback_question,
                        linked_concept_ids=[concept.concept_id],
                        linked_constraint_ids=[f"constraint_{concept.concept_id}"],
                        decision_role=concept.intent,
                    )
                )

        decision_rules = self._build_rules(
            constraints,
            explicit_policies=intent_job.user_intent.decision_policies,
        )

        ontology_note = None
        if payload.base_ontology_id:
            ontology = self.formal_ontology_service.get_base_ontology(payload.base_ontology_id)
            if ontology is not None:
                ontology_note = (
                    f"A ontologia base '{ontology.record.name}' foi usada como ancoragem teorica do vocabulario."
                )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        decision_logic_path = job_dir / "decision_logic.json"
        notes = [
            "Este artefato cobre o Passo 1 do KOA: unpacking da decision logic.",
            "A logica explicita conceitos, entidades, relacoes, restricoes, criterios e regras decisorias antes da camada final de ranking.",
        ]
        if ontology_note:
            notes.append(ontology_note)
        write_json(
            decision_logic_path,
            {
                "job_id": job_id,
                "session_id": payload.session_id,
                "user_intent_job_id": payload.user_intent_job_id,
                "base_ontology_id": payload.base_ontology_id,
                "concepts": [concept.model_dump(mode="json") for concept in concepts],
                "entities": [entity.model_dump(mode="json") for entity in entities],
                "relations": [relation.model_dump(mode="json") for relation in relations],
                "constraints": [constraint.model_dump(mode="json") for constraint in constraints],
                "decision_criteria": [
                    criterion.model_dump(mode="json") for criterion in decision_criteria
                ],
                "decision_rules": [rule.model_dump(mode="json") for rule in decision_rules],
                "notes": notes,
            },
        )

        response = GenerateDecisionLogicJobResponse(
            job_id=job_id,
            status="completed",
            session_id=payload.session_id,
            user_intent_job_id=payload.user_intent_job_id,
            base_ontology_id=payload.base_ontology_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            decision_logic_path=str(decision_logic_path),
            concept_count=len(concepts),
            criterion_count=len(decision_criteria),
            rule_count=len(decision_rules),
            decision_logic_summary=self._build_summary(
                criterion_count=len(decision_criteria),
                rule_count=len(decision_rules),
            ),
            concepts=concepts,
            entities=entities,
            relations=relations,
            constraints=constraints,
            decision_criteria=decision_criteria,
            decision_rules=decision_rules,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateDecisionLogicJobResponse | None:
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateDecisionLogicJobResponse.model_validate(payload)

    def _build_rules(
        self,
        constraints: list[DecisionLogicConstraintArtifact],
        *,
        explicit_policies: list[str],
    ) -> list[DecisionRuleArtifact]:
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

        for item in self.domain_policy_service.DEFAULT_ITEMS:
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
            (item for item in self.domain_policy_service.DEFAULT_ITEMS if item.policy_key == "criticality_high_threshold"),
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

    def _build_summary(self, *, criterion_count: int, rule_count: int) -> str:
        return (
            f"A decision logic consolidou {criterion_count} criterio(s) decisorio(s) "
            f"e {rule_count} regra(s) explicitas antes do ranking final das alternativas."
        )
