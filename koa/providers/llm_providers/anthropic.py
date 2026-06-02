from koa.providers.llm_providers.base import BaseLlmProvider
from koa.providers.llm_providers.schemas import ProviderDefinition


class AnthropicProvider(BaseLlmProvider):
    def definition(self) -> ProviderDefinition:
        return ProviderDefinition(id="anthropic", label="Anthropic")
