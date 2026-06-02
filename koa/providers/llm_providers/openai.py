from koa.providers.llm_providers.base import BaseLlmProvider
from koa.providers.llm_providers.schemas import ProviderDefinition


class OpenAIProvider(BaseLlmProvider):
    def definition(self) -> ProviderDefinition:
        return ProviderDefinition(id="openai", label="OpenAI")
