from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_decision_logic.schemas import (
    DecisionCriterionArtifact,
    DecisionLogicConceptArtifact,
    DecisionLogicEntityArtifact,
    DecisionLogicRelationArtifact,
    DecisionLogicConstraintArtifact,
    GenerateDecisionLogicJobResponse,
    GenerateDecisionLogicRequest,
)
from app.features.generate_decision_logic import service as generate_decision_logic_service
from app.features.extract_user_intent.schemas import GenerateUserIntentJobResponse
from app.features.extract_user_intent import service as extract_user_intent_service
from app.workflows.koa.service_helpers import (
    build_condition_spec,
    build_focus_concepts,
    infer_question_intent,
    question_to_concepts,
)
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateDecisionLogicJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_decision_logic",
        label="Decision logic",
        summary="Concepts, entities, criteria, and rules made explicit before ranking.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_decision_logic")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_logic")

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.session_id and box.get_ref("user_intent_job_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        from app.factories import get_user_information_needs_service, get_formal_ontology_service

        session_id = box.session_id or ""
        base_ontology_id = box.bootstrap_options.base_ontology_id or None

        session = get_user_information_needs_service().get_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")

        intent_job = box.get_artifact("extract_user_intent.response")
        if intent_job is None:
            raise ValueError("extract_user_intent.response not found in box.")

        # Case-specific data is read from the Box. Defaults keep the
        # framework agnostic when no project populates these artifacts.
        heuristic_concepts = box.artifacts.get("heuristic_concepts") or ()
        condition_map = box.artifacts.get("condition_map") or None
        case_corpus_label = box.artifacts.get("case_corpus_label") or "Case corpus"
        case_customer_label = box.artifacts.get("case_customer_label")

        focus_concepts = build_focus_concepts(
            session.user_information_needs,
            candidate_concepts=tuple(heuristic_concepts),
        )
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
                entity_id="entity_corpus",
                label=case_corpus_label,
                entity_type="case_corpus",
                source="uploaded_sources",
                mentions=["case sources"],
            ),
        ]
        relations: list[DecisionLogicRelationArtifact] = []
        if case_customer_label:
            customer_slug = case_customer_label.lower().replace(" ", "_")
            entities.extend([
                DecisionLogicEntityArtifact(
                    entity_id=f"entity_customer_{customer_slug}",
                    label=case_customer_label,
                    entity_type="organization",
                    source="domain_case",
                    mentions=[case_customer_label.lower()],
                ),
                DecisionLogicEntityArtifact(
                    entity_id="entity_provider",
                    label="Prestador ou contratado",
                    entity_type="party",
                    source="domain_case",
                    mentions=["contratado", "prestador", "fornecedor"],
                ),
            ])
            relations.append(
                DecisionLogicRelationArtifact(
                    relation_id=f"rel_provider_serves_{customer_slug}",
                    relation_type="provides_service_to",
                    source_entity_id="entity_provider",
                    target_entity_id=f"entity_customer_{customer_slug}",
                    rationale=(
                        f"A logica decisoria do caso assume um prestador que "
                        f"entrega servicos ou bens a {case_customer_label}."
                    ),
                )
            )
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
                    relation_id=f"rel_corpus_to_{concept.concept_id}",
                    relation_type="may_involve",
                    source_entity_id="entity_corpus",
                    target_entity_id=entity_id,
                    rationale=f"A decisao precisa verificar se o corpus do caso envolve {concept.label.lower()}.",
                )
            )
            predicate, expected_value, truth_requirement, evidence_requirement = build_condition_spec(
                concept.concept_id,
                concept.label,
                condition_map=condition_map,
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

        decision_rules = generate_decision_logic_service.build_rules(
            constraints,
            explicit_policies=intent_job.user_intent.decision_policies,
        )

        ontology_note = None
        if base_ontology_id:
            ontology = get_formal_ontology_service().get_base_ontology(base_ontology_id)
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
                "session_id": session_id,
                "user_intent_job_id": str(box.get_ref("user_intent_job_id", "")),
                "base_ontology_id": base_ontology_id,
                "concepts": [concept.model_dump(mode="json") for concept in concepts],
                "entities": [entity.model_dump(mode="json") for entity in entities],
                "relations": [relation.model_dump(mode="json") for relation in relations],
                "constraints": [constraint.model_dump(mode="json") for constraint in constraints],
                "decision_criteria": [criterion.model_dump(mode="json") for criterion in decision_criteria],
                "decision_rules": [rule.model_dump(mode="json") for rule in decision_rules],
                "notes": notes,
            },
        )

        response = GenerateDecisionLogicJobResponse(
            job_id=job_id,
            status="completed",
            session_id=session_id,
            user_intent_job_id=str(box.get_ref("user_intent_job_id", "")),
            base_ontology_id=base_ontology_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            decision_logic_path=str(decision_logic_path),
            concept_count=len(concepts),
            criterion_count=len(decision_criteria),
            rule_count=len(decision_rules),
            decision_logic_summary=generate_decision_logic_service.build_summary(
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
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="decision_logic_job_id",
        )
        box.set_artifact("generate_decision_logic.response", response)
        box.set_artifact("generate_decision_logic.job_id", response.job_id)
        return box

    def start_job(self, request: GenerateDecisionLogicRequest) -> GenerateDecisionLogicJobResponse:
        store = get_artifact_store()

        data = store.load_by_job_id(request.user_intent_job_id)
        if data is not None:
            intent_resp = GenerateUserIntentJobResponse.model_validate(data)
        else:
            intent_resp = extract_user_intent_service.get_job(request.user_intent_job_id)
            if intent_resp is None:
                raise ValueError(f"User intent job '{request.user_intent_job_id}' was not found.")

        box = PipelineBox()
        box.session_id = request.session_id
        if request.base_ontology_id:
            box.bootstrap_options.base_ontology_id = request.base_ontology_id
        box.set_artifact("extract_user_intent.response", intent_resp)
        box.set_ref("user_intent_job_id", request.user_intent_job_id)

        self.execute(box)
        response = box.get_artifact("generate_decision_logic.response")
        if not isinstance(response, GenerateDecisionLogicJobResponse):
            raise ValueError("Job did not produce a GenerateDecisionLogicJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateDecisionLogicJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDecisionLogicJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateDecisionLogicJobResponse.model_validate(read_json(path, {}))
