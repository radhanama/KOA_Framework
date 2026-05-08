"""
Initial Onboarding — Document → Prolog base models via LLM.

Based on new_notebooks/1_KOA_Onboarding.ipynb

Generic multi-part generation agent.  The *prompt* is injected via
``prompt_template`` so the same engine works for contracts, academic
papers, or any other domain.

Supports any LLM with .generate_content(prompt) → response.text
(e.g. OllamaModel, genai.GenerativeModel).
"""

import os
from pathlib import Path
from typing import Optional

try:
    import google.generativeai as genai
except ImportError:
    genai = None  # optional — not needed when using Ollama

from .llm_caller import (
    LlmCaller,
    CONTINUE_MARKER,
    clean_prolog_text,
    strip_continue_marker,
    merge_by_overlap,
    tail_lines,
    get_finish_reason,
)

# ── Default prompt (domain-agnostic) ────────────────────────────────────
# This is intentionally generic.  Domain-specific prompts (contracts,
# academic papers, …) should be supplied via ``prompt_template``.

_DEFAULT_PROMPT_TEMPLATE = """You are a Knowledge Representation expert specializing in Prolog.
Analyze the text provided and extract facts into a formal Prolog model.

STRICT RULES:
1. Output ONLY valid Prolog code — no markdown, no explanations.
2. Use the original language of the text for string literals and atom values.
3. Structure facts logically; group related predicates together.
4. Each predicate must end with a period (.).
5. Only if you cannot finish due to output limits, end with: {continue_marker}

Text to analyze:
---
{content}
---

Prolog Model:
"""


class OntologyGenerationAgent:
    """
    Reads a text document and calls LLM to generate a Prolog model.
    Supports multi-part generation to avoid output truncation.

    The ``prompt_template`` parameter controls the domain-specific prompt.
    It must contain ``{content}`` and ``{continue_marker}`` placeholders.
    When omitted, a minimal domain-agnostic prompt is used.

    Accepts any LLM with .generate_content(prompt) → response.text
    (e.g. OllamaModel, genai.GenerativeModel).
    """
    
    def __init__(
        self,
        file_path: str,
        model_name: str = "gemini-2.0-flash-lite",
        max_output_tokens: int = 8192,
        temperature: float = 0.2,
        max_continuation_calls: int = 6,
        llm_model=None,
        prompt_template: Optional[str] = None,
    ):
        self.file_path = file_path
        self.content = LlmCaller.read_file(file_path)
        self.prolog_ontology = ""
        self.prompt_template = prompt_template or _DEFAULT_PROMPT_TEMPLATE
        self.model_name = model_name
        self.max_output_tokens = max_output_tokens
        self.temperature = temperature
        self.max_continuation_calls = max_continuation_calls

        # Resolve LLM model
        if llm_model is not None:
            resolved_model = llm_model
        elif genai is not None:
            gemini_api_key = os.environ.get("GOOGLE_API_KEY")
            if not gemini_api_key:
                raise ValueError("Please set the GOOGLE_API_KEY environment variable.")
            genai.configure(api_key=gemini_api_key)
            resolved_model = genai.GenerativeModel(self.model_name)
        else:
            raise RuntimeError(
                "No LLM model provided and google-generativeai is not installed. "
                "Either pass llm_model= or install google-generativeai."
            )

        # Compose LlmCaller — single place for retry / continuation logic
        self._caller = LlmCaller(
            resolved_model,
            sleep_seconds=0,
            max_parts=max_continuation_calls,
        )

    def _generate_ontology_with_llm(self) -> str:
        """Build prompt and delegate multi-part generation to LlmCaller."""
        initial_prompt = self.prompt_template.format(
            content=self.content,
            continue_marker=CONTINUE_MARKER,
        )
        return self._caller.call_with_continuation(initial_prompt)

    # Keep old name for backward compatibility
    _generate_ontology_with_gemini = property(lambda self: self._generate_ontology_with_llm)

    def generate_prolog_ontology(self) -> str:
        """Public method to generate the ontology."""
        self.prolog_ontology = self._generate_ontology_with_llm()
        return self.prolog_ontology

    @classmethod
    def generate_from_content(
        cls,
        content: str,
        llm_model,
        prompt_template: Optional[str] = None,
        *,
        max_continuation_calls: int = 6,
    ) -> str:
        """Generate a Prolog model directly from a content string (no file needed).

        Entry point for pipelines that have text in memory (e.g. Neo4j records).

        Args:
            content:                The text to analyse.
            llm_model:              Any object with .generate_content(prompt) → response.text.
            prompt_template:        Must contain ``{content}`` and ``{continue_marker}``.
                                    Uses the default generic template if None.
            max_continuation_calls: Maximum continuation iterations.
        """
        template = prompt_template or _DEFAULT_PROMPT_TEMPLATE
        initial_prompt = template.format(
            content=content,
            continue_marker=CONTINUE_MARKER,
        )
        caller = LlmCaller(llm_model, max_parts=max_continuation_calls)
        return caller.call_with_continuation(initial_prompt)
