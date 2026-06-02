from abc import ABC, abstractmethod

from koa.features.knowledge_base.schemas import KnowledgeBaseContract, KnowledgeBaseCriterion


class KnowledgeBaseAdapter(ABC):
    adapter_id: str

    @abstractmethod
    def load_contracts(self, *args, **kwargs) -> list[KnowledgeBaseContract]:
        raise NotImplementedError

    @abstractmethod
    def load_criteria(self, *args, **kwargs) -> list[KnowledgeBaseCriterion]:
        raise NotImplementedError

