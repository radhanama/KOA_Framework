from koa.core.models.common import ProviderName
from koa.providers.llm_providers.anthropic import AnthropicProvider
from koa.providers.llm_providers.base import BaseLlmProvider
from koa.providers.llm_providers.gemini import GeminiProvider
from koa.providers.llm_providers.ollama import OllamaProvider
from koa.providers.llm_providers.openai import OpenAIProvider


def get_provider(provider_name: ProviderName) -> BaseLlmProvider:
    providers: dict[ProviderName, BaseLlmProvider] = {
        "gemini": GeminiProvider(),
        "openai": OpenAIProvider(),
        "anthropic": AnthropicProvider(),
        "ollama": OllamaProvider(),
    }
    return providers[provider_name]
