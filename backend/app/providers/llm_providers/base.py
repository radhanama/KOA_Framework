from abc import ABC, abstractmethod

from app.providers.llm_providers.schemas import ProviderDefinition


class BaseLlmProvider(ABC):
    @abstractmethod
    def definition(self) -> ProviderDefinition:
        raise NotImplementedError
