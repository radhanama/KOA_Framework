import re

from app.cases.bndes.semantic_requirements_heuristics import BNDES_HEURISTIC_CONCEPTS
from app.core.text_utils import slugify
from app.extract_semantic_requirements.schemas import (
    SemanticNeedAmbiguity,
    SemanticNeedCondition,
    SemanticNeedEntity,
    SemanticNeedRelation,
    SemanticRequirementConcept,
    SemanticRequirementQuestion,
)


class SemanticRequirementsExtractor:
    def extract(
        self,
        session_text: str,
        contract_models: list[dict],
        clarification_commitments: list[dict] | None = None,
    ) -> tuple[
        list[SemanticRequirementConcept],
        list[SemanticRequirementQuestion],
        list[SemanticNeedEntity],
        list[SemanticNeedRelation],
        list[SemanticNeedCondition],
        list[SemanticNeedAmbiguity],
        list[str],
        list[str],
        list[str],
    ]:
        clarification_commitments = clarification_commitments or []
        combined_text = "\n".join(
            [session_text] + [contract.get("raw_text_preview", "") for contract in contract_models]
        )
        combined_text_lower = combined_text.lower()

        concepts: list[SemanticRequirementConcept] = []
        questions: list[SemanticRequirementQuestion] = []
        entities: list[SemanticNeedEntity] = []
        relations: list[SemanticNeedRelation] = []
        conditions: list[SemanticNeedCondition] = []
        ambiguities: list[SemanticNeedAmbiguity] = []

        generic_notes = [
            "The extractor now persists a first-class semantic unpacking artifact with entities, relations, conditions, and ambiguities.",
            "Question frames are linked to evaluable conditions instead of only to heuristic concept tags.",
        ]
        bndes_specific_notes = [
            "BNDES-specific concept patterns still seed the unpacking stage, but the output now records target entities, target relations, and truth-condition candidates.",
        ]
        heuristic_notes = [
            "This unpacking engine is still pattern-guided, but it now produces explicit semantic structures that later stages can evaluate and ground.",
        ]
        if clarification_commitments:
            heuristic_notes.append(
                "Session-level clarification commitments were applied while unpacking the user need."
            )

        explicit_questions = self._extract_explicit_questions(session_text)
        concept_lookup: dict[str, SemanticRequirementConcept] = {}

        contract_entity = SemanticNeedEntity(
            entity_id="entity_contract_corpus",
            label="BNDES contract corpus",
            entity_type="contract_corpus",
            source="system",
            confidence=1.0,
            qualifiers=["uploaded_case_scope"],
            mentions=["uploaded contracts"],
        )
        entities.append(contract_entity)

        for concept in BNDES_HEURISTIC_CONCEPTS:
            matches = [keyword for keyword in concept.keywords if keyword in combined_text_lower]
            if not matches:
                continue
            concept_lookup[concept.concept_id] = SemanticRequirementConcept(
                concept_id=concept.concept_id,
                label=concept.label,
                description=concept.description,
                source="bndes_heuristic",
                confidence=round(min(1.0, 0.55 + 0.1 * len(matches)), 2),
            )
            entity_id = f"entity_{concept.concept_id}"
            entities.append(
                SemanticNeedEntity(
                    entity_id=entity_id,
                    label=concept.label,
                    entity_type="semantic_target",
                    source="semantic_requirements",
                    confidence=concept_lookup[concept.concept_id].confidence,
                    qualifiers=self._infer_qualifiers(session_text, concept.keywords),
                    mentions=sorted(set(matches)),
                )
            )
            relations.append(
                SemanticNeedRelation(
                    relation_id=f"rel_contract_to_{concept.concept_id}",
                    relation_type="may_involve",
                    source_entity_id=contract_entity.entity_id,
                    target_entity_id=entity_id,
                    source="heuristic_unpacking",
                    confidence=concept_lookup[concept.concept_id].confidence,
                    rationale=f"The need or uploaded contracts mention {concept.label.lower()} indicators.",
                )
            )
            condition = self._build_condition_for_concept(concept.concept_id, concept.label, entity_id)
            conditions.append(condition)
            for default_question in concept.default_questions:
                questions.append(
                    SemanticRequirementQuestion(
                        question_id=f"q_{slugify(default_question)}",
                        question=default_question,
                        intent=concept.intent,
                        source="bndes_heuristic",
                        target_entity_ids=[entity_id],
                        target_relation_ids=[f"rel_contract_to_{concept.concept_id}"],
                        target_condition_ids=[condition.condition_id],
                    )
                )

        if self._mentions_contract_relationship(session_text, combined_text_lower):
            provider_entity = SemanticNeedEntity(
                entity_id="entity_provider",
                label="External provider or contractor",
                entity_type="party",
                source="semantic_requirements",
                confidence=0.72,
                qualifiers=["counterparty"],
                mentions=["contractor", "provider", "supplier"],
            )
            bndes_entity = SemanticNeedEntity(
                entity_id="entity_bndes",
                label="BNDES",
                entity_type="organization",
                source="semantic_requirements",
                confidence=0.9,
                qualifiers=["contracting_authority"],
                mentions=["bndes"],
            )
            entities.extend([provider_entity, bndes_entity])
            relations.append(
                SemanticNeedRelation(
                    relation_id="rel_provider_serves_bndes",
                    relation_type="provides_service_to",
                    source_entity_id=provider_entity.entity_id,
                    target_entity_id=bndes_entity.entity_id,
                    source="semantic_requirements",
                    confidence=0.74,
                    rationale="The BNDES contract case assumes a provider/contractor delivering services or goods to BNDES.",
                )
            )

        for question in explicit_questions:
            linked_entity_ids, linked_relation_ids, linked_condition_ids = self._link_question_to_unpacking(
                question=question,
                entities=entities,
                relations=relations,
                conditions=conditions,
            )
            questions.append(
                SemanticRequirementQuestion(
                    question_id=f"q_{slugify(question)}",
                    question=question,
                    intent=self._infer_intent(question),
                    source="user_information_needs",
                    target_entity_ids=linked_entity_ids,
                    target_relation_ids=linked_relation_ids,
                    target_condition_ids=linked_condition_ids,
                )
            )

        ambiguities.extend(
            self._detect_ambiguities(
                session_text,
                questions,
                entities,
                conditions,
                clarification_commitments,
            )
        )
        self._apply_clarification_commitments(
            clarification_commitments=clarification_commitments,
            entities=entities,
            relations=relations,
            conditions=conditions,
            questions=questions,
        )

        questions = self._deduplicate_questions(questions)
        concepts = self._deduplicate_concepts(list(concept_lookup.values()))
        entities = self._deduplicate_entities(entities)
        relations = self._deduplicate_relations(relations)
        conditions = self._deduplicate_conditions(conditions)
        ambiguities = self._deduplicate_ambiguities(ambiguities)

        return (
            concepts,
            questions,
            entities,
            relations,
            conditions,
            ambiguities,
            generic_notes,
            bndes_specific_notes,
            heuristic_notes,
        )

    def _build_condition_for_concept(
        self,
        concept_id: str,
        label: str,
        entity_id: str,
    ) -> SemanticNeedCondition:
        condition_map = {
            "sensitive_information": (
                "requires_sensitive_information_evidence",
                "present",
                "At least one clause, fact, or evidence item must indicate confidential, personal, or restricted information handling.",
                "Evidence should mention confidentiality, secrecy, personal data, or LGPD obligations.",
            ),
            "administrative_access": (
                "requires_privileged_access_evidence",
                "present",
                "At least one grounded artifact must indicate privileged, administrator, or elevated access.",
                "Evidence should mention administrator, privileged access, profile management, or access control powers.",
            ),
            "subcontracting": (
                "requires_subcontracting_rule",
                "present",
                "At least one grounded artifact must confirm whether subcontracting, assignment, or transfer of execution is allowed, prohibited, or conditioned.",
                "Evidence should mention subcontracting, assignment, transfer, succession, or cession clauses.",
            ),
            "audit_rights": (
                "requires_audit_right",
                "present",
                "At least one grounded artifact must indicate audit, inspection, verification, or oversight rights.",
                "Evidence should mention audit, inspection, oversight, or verification rights held by BNDES.",
            ),
            "critical_process": (
                "requires_critical_process_support",
                "present",
                "At least one grounded artifact must show support for core systems, critical services, or critical operational processes.",
                "Evidence should mention critical service, essential service, core system, production environment, or mission-critical support.",
            ),
        }
        predicate, expected_value, truth_requirement, evidence_requirement = condition_map.get(
            concept_id,
            (
                f"requires_{concept_id}",
                "present",
                f"At least one grounded artifact must confirm the presence of {label.lower()}.",
                f"Evidence should explicitly support {label.lower()}.",
            ),
        )
        return SemanticNeedCondition(
            condition_id=f"condition_{concept_id}",
            label=f"Need condition for {label.lower()}",
            condition_kind="truth_requirement",
            subject_entity_ids=[entity_id],
            predicate=predicate,
            expected_value=expected_value,
            source="semantic_requirements",
            truth_requirement=truth_requirement,
            evidence_requirement=evidence_requirement,
            confidence=0.8,
            related_concept_ids=[concept_id],
        )

    def _extract_explicit_questions(self, session_text: str) -> list[str]:
        questions = []
        for chunk in session_text.split("?"):
            chunk = chunk.strip()
            if chunk and len(chunk.split()) >= 4:
                questions.append(f"{chunk}?")
        if not questions:
            for sentence in re.split(r"[.\n]+", session_text):
                sentence = sentence.strip()
                if len(sentence.split()) >= 6:
                    questions.append(f"Should the framework determine whether {sentence.lower()}?")
                    break
        return questions

    def _infer_qualifiers(self, session_text: str, keywords: tuple[str, ...]) -> list[str]:
        lowered = session_text.lower()
        qualifiers: list[str] = []
        for token in ("critical", "high", "sensitive", "privileged", "administrative", "personal"):
            if token in lowered and token not in qualifiers:
                qualifiers.append(token)
        for keyword in keywords:
            if keyword in lowered and keyword not in qualifiers:
                qualifiers.append(keyword)
        return qualifiers[:6]

    def _mentions_contract_relationship(self, session_text: str, combined_text_lower: str) -> bool:
        lowered = session_text.lower()
        return any(
            token in lowered or token in combined_text_lower
            for token in ("contract", "contractor", "service", "provider", "supplier")
        )

    def _link_question_to_unpacking(
        self,
        *,
        question: str,
        entities: list[SemanticNeedEntity],
        relations: list[SemanticNeedRelation],
        conditions: list[SemanticNeedCondition],
    ) -> tuple[list[str], list[str], list[str]]:
        lowered = question.lower()
        entity_ids = [
            entity.entity_id
            for entity in entities
            if any(
                mention.lower() in lowered
                for mention in ([entity.label] + entity.mentions + entity.qualifiers)
                if mention
            )
        ]
        if not entity_ids:
            entity_ids = [entity.entity_id for entity in entities if entity.entity_type == "semantic_target"][:2]
        relation_ids = [
            relation.relation_id
            for relation in relations
            if relation.source_entity_id in entity_ids or relation.target_entity_id in entity_ids
        ]
        condition_ids = [
            condition.condition_id
            for condition in conditions
            if any(entity_id in condition.subject_entity_ids for entity_id in entity_ids)
        ]
        return entity_ids[:4], relation_ids[:4], condition_ids[:4]

    def _infer_intent(self, question: str) -> str:
        lowered = question.lower()
        if any(token in lowered for token in ("critical", "risk", "sensitive", "lgpd", "access")):
            return "information_security"
        if any(token in lowered for token in ("payment", "price", "guarantee", "penalty")):
            return "contractual_control"
        return "case_assessment"

    def _detect_ambiguities(
        self,
        session_text: str,
        questions: list[SemanticRequirementQuestion],
        entities: list[SemanticNeedEntity],
        conditions: list[SemanticNeedCondition],
        clarification_commitments: list[dict],
    ) -> list[SemanticNeedAmbiguity]:
        ambiguities: list[SemanticNeedAmbiguity] = []
        lowered = session_text.lower()
        resolved_questions = {str(item.get("question", "")).strip() for item in clarification_commitments}
        if "criticality" in lowered or "critical" in lowered:
            if (
                "What should count as criticality in this case?" not in resolved_questions
                and not any(condition.predicate == "requires_critical_process_support" for condition in conditions)
            ):
                ambiguities.append(
                    SemanticNeedAmbiguity(
                        ambiguity_id="ambiguity_criticality_scope",
                        category="threshold_ambiguity",
                        question="What should count as criticality in this case?",
                        why_ambiguous="The user need mentions criticality, but the current unpacking does not know whether that means sensitive data handling, privileged access, support for a core process, or some combination of them.",
                        options=[
                            "Treat criticality as support for a critical process.",
                            "Treat criticality as privileged or administrative access.",
                            "Treat criticality as a combination of risk indicators.",
                        ],
                        recommended_option="Treat criticality as a combination of risk indicators.",
                        needs_user_input=True,
                    )
                )
        if (
            "Which contractual entities or obligations should this need evaluate?" not in resolved_questions
            and any(question.source == "user_information_needs" for question in questions)
            and not entities
        ):
            ambiguities.append(
                SemanticNeedAmbiguity(
                    ambiguity_id="ambiguity_missing_targets",
                    category="intent_ambiguity",
                    question="Which contractual entities or obligations should this need evaluate?",
                    why_ambiguous="The user asked a high-level question, but the unpacking could not confidently map it to explicit contractual targets.",
                    options=[
                        "Focus on contract clauses only.",
                        "Focus on parties, duties, and permissions.",
                        "Ask for clarification before grounding.",
                    ],
                    recommended_option="Focus on parties, duties, and permissions.",
                    needs_user_input=True,
                )
            )
        if (
            "Should the need be grounded as one combined decision or as multiple separate checks?" not in resolved_questions
            and "or" in lowered
            and len(questions) <= 1
        ):
            ambiguities.append(
                SemanticNeedAmbiguity(
                    ambiguity_id="ambiguity_disjunctive_need",
                    category="intent_ambiguity",
                    question="Should the need be grounded as one combined decision or as multiple separate checks?",
                    why_ambiguous="The user need contains disjunctive language that may represent multiple evaluable questions.",
                    options=[
                        "Treat it as one combined decision.",
                        "Split it into multiple separate checks.",
                    ],
                    recommended_option="Split it into multiple separate checks.",
                    needs_user_input=False,
                )
            )
        return ambiguities

    def _apply_clarification_commitments(
        self,
        *,
        clarification_commitments: list[dict],
        entities: list[SemanticNeedEntity],
        relations: list[SemanticNeedRelation],
        conditions: list[SemanticNeedCondition],
        questions: list[SemanticRequirementQuestion],
    ) -> None:
        if not clarification_commitments:
            return
        selected_options = {
            str(item.get("question", "")).strip(): str(item.get("selected_option", "")).strip().lower()
            for item in clarification_commitments
        }
        criticality_choice = selected_options.get("What should count as criticality in this case?")
        if criticality_choice and "combination" in criticality_choice:
            entity = SemanticNeedEntity(
                entity_id="entity_combined_criticality",
                label="Combined criticality assessment",
                entity_type="semantic_target",
                source="clarification_commitment",
                confidence=0.92,
                qualifiers=["clarified_by_user"],
                mentions=["combined criticality"],
            )
            entities.append(entity)
            conditions.append(
                SemanticNeedCondition(
                    condition_id="condition_combined_criticality",
                    label="Need condition for combined criticality",
                    condition_kind="clarified_truth_requirement",
                    subject_entity_ids=[entity.entity_id],
                    predicate="requires_combined_risk_indicators",
                    expected_value="present",
                    source="clarification_commitment",
                    truth_requirement="Criticality should be grounded as a combination of risk indicators instead of a single signal.",
                    evidence_requirement="Evidence should jointly support critical process, privileged access, sensitive information, or equivalent risk indicators.",
                    confidence=0.92,
                    related_concept_ids=["critical_process", "administrative_access", "sensitive_information"],
                )
            )
        split_choice = selected_options.get(
            "Should the need be grounded as one combined decision or as multiple separate checks?"
        )
        if split_choice and "multiple" in split_choice:
            for question in questions:
                if question.source == "user_information_needs":
                    question.target_condition_ids = list(dict.fromkeys(question.target_condition_ids))

    def _deduplicate_questions(
        self,
        questions: list[SemanticRequirementQuestion],
    ) -> list[SemanticRequirementQuestion]:
        unique: dict[str, SemanticRequirementQuestion] = {}
        for question in questions:
            unique[question.question.lower()] = question
        return list(unique.values())

    def _deduplicate_concepts(
        self,
        concepts: list[SemanticRequirementConcept],
    ) -> list[SemanticRequirementConcept]:
        unique: dict[str, SemanticRequirementConcept] = {}
        for concept in concepts:
            unique[concept.concept_id] = concept
        return list(unique.values())

    def _deduplicate_entities(self, entities: list[SemanticNeedEntity]) -> list[SemanticNeedEntity]:
        unique: dict[str, SemanticNeedEntity] = {}
        for entity in entities:
            if entity.entity_id not in unique:
                unique[entity.entity_id] = entity
                continue
            current = unique[entity.entity_id]
            unique[entity.entity_id] = current.model_copy(
                update={
                    "qualifiers": sorted(set(current.qualifiers + entity.qualifiers)),
                    "mentions": sorted(set(current.mentions + entity.mentions)),
                    "confidence": max(current.confidence, entity.confidence),
                }
            )
        return list(unique.values())

    def _deduplicate_relations(self, relations: list[SemanticNeedRelation]) -> list[SemanticNeedRelation]:
        unique: dict[str, SemanticNeedRelation] = {}
        for relation in relations:
            key = f"{relation.relation_type}:{relation.source_entity_id}:{relation.target_entity_id}"
            unique[key] = relation
        return list(unique.values())

    def _deduplicate_conditions(self, conditions: list[SemanticNeedCondition]) -> list[SemanticNeedCondition]:
        unique: dict[str, SemanticNeedCondition] = {}
        for condition in conditions:
            unique[condition.condition_id] = condition
        return list(unique.values())

    def _deduplicate_ambiguities(self, ambiguities: list[SemanticNeedAmbiguity]) -> list[SemanticNeedAmbiguity]:
        unique: dict[str, SemanticNeedAmbiguity] = {}
        for ambiguity in ambiguities:
            unique[ambiguity.ambiguity_id] = ambiguity
        return list(unique.values())
