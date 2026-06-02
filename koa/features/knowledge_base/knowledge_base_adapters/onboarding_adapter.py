from koa.features.execute_onboarding.schemas import OnboardingJobResponse
from koa.features.knowledge_base.knowledge_base_adapters.base import KnowledgeBaseAdapter
from koa.features.knowledge_base.schemas import KnowledgeBaseContract, KnowledgeBaseCriterion


class OnboardingKnowledgeBaseAdapter(KnowledgeBaseAdapter):
    adapter_id = "onboarding_contracts"

    def load_contracts(self, onboarding_job: OnboardingJobResponse) -> list[KnowledgeBaseContract]:
        return [
            KnowledgeBaseContract(
                contract_id=contract.contract_id,
                source_path=contract.source_path,
                source_name=contract.source_path.split("/")[-1].split("\\")[-1],
                file_type=contract.file_type,
                clause_count=contract.clause_count,
                text_length=contract.text_length,
                matched_criteria=[],
            )
            for contract in onboarding_job.contracts
        ]

    def load_criteria(self, *args, **kwargs) -> list[KnowledgeBaseCriterion]:
        return []
