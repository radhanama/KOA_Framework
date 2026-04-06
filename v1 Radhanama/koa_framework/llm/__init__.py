"""LLM providers and utilities for the KOA Framework.

Canonical location for:
  - OllamaModel                      (GPU-backed via llama.cpp)
  - SimpleLLMProvider               (legacy, uses ollama Python package)
  - call_llm_with_retry / call_llm_json  (shared retry utilities)
  - auto_detect_llm                 (Ollama → Gemini → None)

Note: Embedding providers (OllamaEmbedder, EmbeddingProvider ABC) live in
the instance layer (app.instances.graph), not in the framework.
"""

from .ollama_model import OllamaModel, OllamaResponse
from .simple_provider import SimpleLLMProvider
from .utils import (
    call_llm_with_retry,
    call_llm_json,
    call_gemini_with_retry,
    call_gemini_json,
    strip_markdown_fences,
    auto_detect_llm,
)

__all__ = [
    "OllamaModel",
    "OllamaResponse",
    "SimpleLLMProvider",
    "call_llm_with_retry",
    "call_llm_json",
    "call_gemini_with_retry",
    "call_gemini_json",
    "strip_markdown_fences",
    "auto_detect_llm",
]
