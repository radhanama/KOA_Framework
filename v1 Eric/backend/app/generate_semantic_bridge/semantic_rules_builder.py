from app.cases.bndes.semantic_bridge_heuristics import BNDES_BRIDGE_HEURISTICS
from app.generate_semantic_bridge.schemas import (
    SemanticBridgeCondition,
    SemanticBridgeCriterion,
    SemanticBridgeMapping,
    SemanticBridgeSignature,
)


class SemanticRulesBuilder:
    def build(
        self,
        criteria: list[SemanticBridgeCriterion],
        concepts: list[dict],
        entities: list[dict],
        relations: list[dict],
        conditions: list[dict],
        question_frames: list[dict],
    ) -> tuple[list[SemanticBridgeSignature], list[SemanticBridgeMapping], list[SemanticBridgeCondition]]:
        concept_ids = {concept["concept_id"] for concept in concepts}
        question_frames_by_id = {question["question_id"]: question for question in question_frames}
        conditions_by_id = {condition["condition_id"]: condition for condition in conditions}
        entities_by_id = {entity["entity_id"]: entity for entity in entities}
        relations_by_id = {relation["relation_id"]: relation for relation in relations}

        signatures: list[SemanticBridgeSignature] = []
        mappings: list[SemanticBridgeMapping] = []
        bridge_conditions: list[SemanticBridgeCondition] = []

        for criterion in criteria:
            topic_tags: list[str] = []
            action_tags: list[str] = []
            aliases: list[str] = []
            normalized_concepts = sorted(set(criterion.target_concepts))
            for heuristic in BNDES_BRIDGE_HEURISTICS:
                if heuristic.concept_id in concept_ids or heuristic.concept_id in criterion.target_concepts:
                    topic_tags.extend(heuristic.topic_tags)
                    action_tags.extend(heuristic.action_tags)
                    aliases.extend(heuristic.aliases)

            signatures.append(
                SemanticBridgeSignature(
                    criterion_id=criterion.criterion_id,
                    topic_tags=sorted(set(topic_tags)),
                    action_tags=sorted(set(action_tags)),
                    aliases=sorted(set(aliases)),
                    normalized_concepts=normalized_concepts,
                )
            )

            question = question_frames_by_id.get(criterion.question_id, {})
            target_labels = [
                entities_by_id.get(entity_id, {}).get("label", entity_id)
                for entity_id in criterion.target_entity_ids
            ]
            relation_labels = [
                relations_by_id.get(relation_id, {}).get("relation_type", relation_id)
                for relation_id in criterion.target_relation_ids
            ]
            gap_notes = []
            if not criterion.required_condition_ids:
                gap_notes.append("No explicit truth-condition requirement was attached to this criterion.")
            if not criterion.target_entity_ids:
                gap_notes.append("The criterion has no explicit target entity mapping yet.")
            mappings.append(
                SemanticBridgeMapping(
                    mapping_id=f"mapping_{criterion.criterion_id}",
                    question_id=criterion.question_id,
                    source_fragment=question.get("question", criterion.label),
                    mapped_entity_ids=criterion.target_entity_ids,
                    mapped_relation_ids=criterion.target_relation_ids,
                    mapped_condition_ids=criterion.required_condition_ids,
                    unresolved_gaps=gap_notes,
                    rationale=(
                        f"The bridge aligns the question with entities {', '.join(target_labels) or 'none'} "
                        f"and relations {', '.join(relation_labels) or 'none'}."
                    ),
                )
            )

            for condition_id in criterion.required_condition_ids:
                condition = conditions_by_id.get(condition_id)
                if not condition:
                    continue
                evidence_terms = sorted(
                    {
                        *criterion.target_concepts,
                        *topic_tags,
                        *action_tags,
                        *aliases,
                        *[
                            term
                            for term in (
                                condition.get("predicate", ""),
                                condition.get("expected_value", ""),
                                condition.get("label", ""),
                            )
                            if term
                        ],
                    }
                )
                bridge_conditions.append(
                    SemanticBridgeCondition(
                        condition_id=condition_id,
                        criterion_id=criterion.criterion_id,
                        label=condition.get("label", condition_id),
                        predicate=condition.get("predicate", ""),
                        expected_value=condition.get("expected_value", ""),
                        evaluation_rule=condition.get(
                            "truth_requirement",
                            "Match the required semantic condition against grounded evidence.",
                        ),
                        evidence_terms=[term for term in evidence_terms if len(term) >= 3][:20],
                    )
                )

        return signatures, mappings, bridge_conditions
