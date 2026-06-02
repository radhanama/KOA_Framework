from koa.providers.llm_providers.base import BaseLlmProvider
from koa.providers.llm_providers.schemas import ProviderDefinition


class OllamaProvider(BaseLlmProvider):
    def definition(self) -> ProviderDefinition:
        return ProviderDefinition(id="ollama", label="Ollama")
