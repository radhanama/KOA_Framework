from koa.core.text_utils import slugify
from koa.features.generate_semantic_bridge.schemas import SemanticBridgeCriterion


class CriteriaModelBuilder:
    def build(
        self,
        question_frames: list[dict],
        concepts: list[dict],
        entities: list[dict],
        relations: list[dict],
        conditions: list[dict],
    ) -> list[SemanticBridgeCriterion]:
        concept_ids = [concept["concept_id"] for concept in concepts]
        condition_concepts = {
            condition["condition_id"]: condition.get("related_concept_ids", [])
            for condition in conditions
        }
        criteria: list[SemanticBridgeCriterion] = []
        seen_signatures: set[tuple] = set()
        for index, question in enumerate(question_frames, start=1):
            has_question_targets = bool(
                question.get("target_entity_ids")
                or question.get("target_relation_ids")
                or question.get("target_condition_ids")
                or question.get("target_concepts")
            )
            signature = (
                question.get("intent", ""),
                tuple(sorted(question.get("target_entity_ids", []))),
                tuple(sorted(question.get("target_relation_ids", []))),
                tuple(sorted(question.get("target_condition_ids", []))),
                "" if has_question_targets else question.get("question_id", ""),
            )
            if signature in seen_signatures:
                continue
            seen_signatures.add(signature)
            target_concepts = self._resolve_target_concepts(
                question=question,
                concept_ids=concept_ids,
                condition_concepts=condition_concepts,
            )
            criteria.append(
                SemanticBridgeCriterion(
                    criterion_id=f"criterion_{index:03d}",
                    label=f"Critério para {slugify(question['question'])}",
                    question_id=question["question_id"],
                    intent=question["intent"],
                    target_concepts=target_concepts,
                    target_entity_ids=question.get("target_entity_ids", []),
                    target_relation_ids=question.get("target_relation_ids", []),
                    required_condition_ids=question.get("target_condition_ids", []),
                    evaluation_mode="all_required"
                    if question.get("target_condition_ids")
                    else "best_effort",
                )
            )
        return criteria

    def _resolve_target_concepts(
        self,
        *,
        question: dict,
        concept_ids: list[str],
        condition_concepts: dict[str, list[str]],
    ) -> list[str]:
        resolved: list[str] = []
        for concept_id in question.get("target_concepts", []):
            if concept_id in concept_ids and concept_id not in resolved:
                resolved.append(concept_id)
        for condition_id in question.get("target_condition_ids", []):
            for concept_id in condition_concepts.get(condition_id, []):
                if concept_id in concept_ids and concept_id not in resolved:
                    resolved.append(concept_id)
        for entity_id in question.get("target_entity_ids", []):
            if not entity_id.startswith("entity_"):
                continue
            concept_id = entity_id.removeprefix("entity_")
            if concept_id in concept_ids and concept_id not in resolved:
                resolved.append(concept_id)
        return resolved
