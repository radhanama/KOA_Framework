from app.core.text_utils import slugify
from app.generate_semantic_bridge.schemas import SemanticBridgeCriterion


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
        criteria: list[SemanticBridgeCriterion] = []
        for index, question in enumerate(question_frames, start=1):
            criteria.append(
                SemanticBridgeCriterion(
                    criterion_id=f"criterion_{index:03d}",
                    label=f"Criterion for {slugify(question['question'])}",
                    question_id=question["question_id"],
                    intent=question["intent"],
                    target_concepts=question.get("target_concepts", concept_ids)
                    or concept_ids,
                    target_entity_ids=question.get("target_entity_ids", []),
                    target_relation_ids=question.get("target_relation_ids", []),
                    required_condition_ids=question.get("target_condition_ids", []),
                    evaluation_mode="all_required"
                    if question.get("target_condition_ids")
                    else "best_effort",
                )
            )
        return criteria
