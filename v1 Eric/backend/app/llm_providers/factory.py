from app.core.models.common import ProviderName
from app.llm_providers.anthropic import AnthropicProvider
from app.llm_providers.base import BaseLlmProvider
from app.llm_providers.gemini import GeminiProvider
from app.llm_providers.openai import OpenAIProvider


def get_provider(provider_name: ProviderName) -> BaseLlmProvider:
    providers: dict[ProviderName, BaseLlmProvider] = {
        "gemini": GeminiProvider(),
        "openai": OpenAIProvider(),
        "anthropic": AnthropicProvider(),
    }
    return providers[provider_name]
