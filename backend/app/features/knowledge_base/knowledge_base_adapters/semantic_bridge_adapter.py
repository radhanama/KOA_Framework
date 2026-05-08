from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse
from app.features.knowledge_base.knowledge_base_adapters.base import KnowledgeBaseAdapter
from app.features.knowledge_base.schemas import KnowledgeBaseContract, KnowledgeBaseCriterion


class SemanticBridgeKnowledgeBaseAdapter(KnowledgeBaseAdapter):
    adapter_id = "semantic_bridge_criteria"

    def load_contracts(self, *args, **kwargs) -> list[KnowledgeBaseContract]:
        return []

    def load_criteria(self, semantic_bridge_job: SemanticBridgeJobResponse) -> list[KnowledgeBaseCriterion]:
        signatures_by_criterion = {
            signature.criterion_id: signature for signature in semantic_bridge_job.signatures
        }
        criteria: list[KnowledgeBaseCriterion] = []
        for criterion in semantic_bridge_job.criteria:
            signature = signatures_by_criterion.get(criterion.criterion_id)
            criteria.append(
                KnowledgeBaseCriterion(
                    criterion_id=criterion.criterion_id,
                    label=criterion.label,
                    question_id=criterion.question_id,
                    intent=criterion.intent,
                    target_concepts=criterion.target_concepts,
                    target_entity_ids=criterion.target_entity_ids,
                    target_relation_ids=criterion.target_relation_ids,
                    required_condition_ids=criterion.required_condition_ids,
                    topic_tags=signature.topic_tags if signature else [],
                    action_tags=signature.action_tags if signature else [],
                    aliases=signature.aliases if signature else [],
                    evidence_count=0,
                    contract_ids=[],
                )
            )
        return criteria
