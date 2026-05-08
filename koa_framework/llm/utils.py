"""Shared LLM call utilities — retry, JSON parsing, markdown fence stripping.

Consolidates retry logic that was duplicated across multiple modules.

All functions work with any model implementing:
    model.generate_content(prompt) → response.text
"""

import inspect
import json
import logging
import re
import time
from typing import Any, Dict

logger = logging.getLogger(__name__)


# ═══════════════════════════════════════════════════════════════════════════
#  Text cleaning helpers
# ═══════════════════════════════════════════════════════════════════════════

def strip_markdown_fences(text: str) -> str:
    """Remove markdown code fences (```prolog/json/... ```) from LLM output."""
    text = re.sub(r"```(?:prolog|pl|json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```\s*$", "", text).strip()
    return text


def remove_bad_controls(text: str) -> str:
    """Remove BOM and non-printable control characters that break JSON parsing."""
    text = text.replace("\ufeff", "")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text


# ═══════════════════════════════════════════════════════════════════════════
#  call_llm_with_retry — returns stripped text
# ═══════════════════════════════════════════════════════════════════════════

def call_llm_with_retry(
    model,
    prompt: str,
    label: str = "",
    max_retries: int = 3,
    backoff_seconds: float = 30.0,
) -> str:
    """Call LLM with exponential backoff on errors, return cleaned text.

    Works with any model implementing .generate_content(prompt) → response.text
    (i.e., OllamaModel or genai.GenerativeModel).
    """
    for attempt in range(1, max_retries + 1):
        try:
            response = model.generate_content(prompt)
            raw_text = response.text.strip()
            return strip_markdown_fences(raw_text)
        except Exception as exc:
            error_message = str(exc).lower()
            is_rate_limit = any(
                keyword in error_message
                for keyword in ["429", "rate", "quota", "resource_exhausted"]
            )
            if attempt < max_retries:
                wait_seconds = backoff_seconds * (attempt if is_rate_limit else attempt * 0.5)
                error_type = "Rate limit" if is_rate_limit else "Error"
                logger.warning(
                    f"    ⏳ {error_type} ({label}), "
                    f"retry {attempt}/{max_retries} in {wait_seconds:.0f}s"
                )
                time.sleep(wait_seconds)
            else:
                raise
    return ""


# Backward-compatible alias
call_gemini_with_retry = call_llm_with_retry


# ═══════════════════════════════════════════════════════════════════════════
#  call_llm_json — returns parsed dict
# ═══════════════════════════════════════════════════════════════════════════

def call_llm_json(
    prompt: str,
    model: object = None,
    model_name: str = "gemini-2.0-flash-lite",
    sleep_seconds: float = 20.0,
    max_tries: int = 6,
) -> Dict[str, Any]:
    """Call LLM and return parsed JSON dict.  Robust to fences, BOM, control chars.

    Args:
        prompt: The prompt to send.
        model: Any object with .generate_content(prompt) → response.text.
               When None, creates a Gemini model from model_name (legacy).
        model_name: Gemini model name used only when model is None.
        sleep_seconds: Base sleep between retries.
        max_tries: Maximum number of attempts.
    """
    if model is None:
        try:
            import google.generativeai as genai
            model = genai.GenerativeModel(model_name)
        except ImportError:
            raise RuntimeError(
                "google-generativeai not installed and no model object provided. "
                "Pass a model (e.g. OllamaModel) or install google-generativeai."
            )

    # Detect if the model's generate_content accepts **kwargs (e.g. OllamaModel).
    # Gemini models only accept the prompt positional arg, so response_format
    # must not be forwarded to them.
    _sig = inspect.signature(model.generate_content)
    _accepts_kwargs = any(
        p.kind == inspect.Parameter.VAR_KEYWORD
        for p in _sig.parameters.values()
    )

    last_err = None
    for attempt in range(1, max_tries + 1):
        try:
            if _accepts_kwargs:
                resp = model.generate_content(prompt, response_format="json")
            else:
                resp = model.generate_content(prompt)
            text = resp.text

            if isinstance(text, dict):
                return text
            if not isinstance(text, str):
                raise TypeError(f"LLM returned non-str: {type(text)}")

            t = strip_markdown_fences(text)
            t = remove_bad_controls(t)
            obj = json.loads(t, strict=False)
            return obj

        except Exception as e:
            last_err = e
            logger.warning(f"    ⚠️ attempt {attempt}/{max_tries} failed: {e}")
            time.sleep(sleep_seconds)

    raise RuntimeError(f"LLM failed after {max_tries} tries. Last error: {last_err}")


# Backward-compatible alias
call_gemini_json = call_llm_json


# ═══════════════════════════════════════════════════════════════════════════
#  Auto-detect LLM helper
# ═══════════════════════════════════════════════════════════════════════════

def auto_detect_llm(
    model_env: str = "LLM_MODEL",
    default_model: str = "qwen2.5:3b",
    gemini_model: str = "gemini-2.0-flash-lite",
    api_key_env: str = "GOOGLE_API_KEY",
):
    """Auto-detect best available LLM: Ollama → Gemini → None.

    Returns an object with .generate_content(prompt) → response.text,
    or None if no LLM is available.
    """
    import os

    # Try Ollama first
    try:
        from koa_framework.llm.ollama_model import OllamaModel
        ollama_model = os.getenv(model_env, default_model)
        return OllamaModel(model_name=ollama_model)
    except Exception:
        pass

    # Gemini fallback
    try:
        import google.generativeai as genai
        api_key = os.environ.get(api_key_env)
        if api_key:
            genai.configure(api_key=api_key)
            return genai.GenerativeModel(gemini_model)
    except ImportError:
        pass

    return None
