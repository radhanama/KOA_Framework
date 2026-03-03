"""
Bootstrap-Guided Onboarding
Documents + TBox bootstrap + example model → better Prolog models

Based on new_notebooks/3_KOA_Onboarding_from_Bootstrap.ipynb

Domain-agnostic: the prompt references "ontology definition" and "text"
without assuming a specific domain (contracts, papers, etc.).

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

from .llm_caller import LlmCaller, CONTINUE_MARKER, clean_prolog_text, dedup_lines


class ModelGenerationAgent:
    """
    Reads a document text and generates a Prolog model using a bootstrap + example.
    Supports multi-part generation to avoid output truncation.

    Accepts any LLM with .generate_content(prompt) → response.text
    (e.g. OllamaModel, genai.GenerativeModel).
    """

    def __init__(
        self,
        file_path: str,
        bootstrap: str,
        example: str,
        model_name: str = "gemini-2.0-flash-lite",
        sleep_seconds: int = 3,
        max_parts: int = 2,
        llm_model=None,
    ):
        self.file_path = file_path
        self.content = LlmCaller.read_file(file_path)
        self.bootstrap = bootstrap
        self.example = example
        self.prolog_model = None
        self.model_name = model_name
        self.sleep_seconds = sleep_seconds
        self.max_parts = max_parts

        # Resolve LLM model
        if llm_model is not None:
            resolved_model = llm_model
        elif genai is not None:
            gemini_api_key = os.environ.get("GOOGLE_API_KEY")
            if not gemini_api_key:
                raise ValueError("Please set the GOOGLE_API_KEY environment variable.")
            genai.configure(api_key=gemini_api_key)
            resolved_model = genai.GenerativeModel(model_name)
        else:
            raise RuntimeError(
                "No LLM model provided and google-generativeai is not installed. "
                "Either pass llm_model= or install google-generativeai."
            )

        # Compose LlmCaller
        self._caller = LlmCaller(
            resolved_model,
            sleep_seconds=sleep_seconds,
            max_parts=max_parts,
        )

    def _build_initial_prompt(self) -> str:
        return f"""
You are a knowledge representation and Prolog expert.
Based on the following ontology definition and the text, generate a formal Prolog model using the output example.
The output must be ONLY Prolog code (no explanations, no markdown fences).
Use the original language of the text for identifiers/labels when applicable.

CRITICAL PROLOG SYNTAX RULES:
1. IDs that contain hex digits (e.g. 275361424a68b398) MUST be wrapped in single quotes:
   CORRECT: producao('275361424a68b398', "Title", 2024, "Article").
   WRONG:   producao(275361424a68b398, "Title", 2024, "Article").
   Without single quotes, SWI-Prolog raises a syntax error (operator expected).
2. Text strings use double quotes: "Natural Language Processing".
3. NEVER generate :- module(...) declarations. They isolate predicates from the user
   module and make the KB invisible to queries. Use :- discontiguous instead if needed.
4. NEVER generate :- consult(...) or :- use_module(...) with relative paths.
   Relative paths fail when the KB is loaded from a different working directory.
5. subcampo_de/2 takes exactly 2 args: subcampo_de("SubField", "ParentField").
   To link a production to a research area use: pesquisa_area('prod_id', "Area").
   NEVER generate subcampo_de/3.
6. Each fact ends with a period. No semicolons as terminators.

CRITICAL OUTPUT RULES:
- Output ONLY Prolog code.
- Prefer one fact per line ending with a period.
- Do NOT include comments unless they are already present in the example style.
- Ensure the output is syntactically valid Prolog.

Ontology Definition:
---
{self.bootstrap}
---

Output Example:
---
{self.example}
---

Text to analyze:
---
{self.content}
---

Prolog Model (PART 1):
""".strip()

    def _build_continuation_prompt(self, so_far: str) -> str:
        return f"""
You are continuing the generation of a Prolog model that was truncated due to output limits.

You MUST:
- Continue from where you stopped.
- Output ONLY the remaining Prolog code (new facts/rules).
- DO NOT repeat any fact or rule already produced.
- DO NOT include markdown fences, explanations, or headings.
- Keep the same naming conventions and style.
- Ensure each new fact ends with a period.

Already generated Prolog (DO NOT REPEAT):
---
{so_far}
---

Continue the Prolog model (NEXT PART):
""".strip()

    def generate_prolog_model(self) -> str:
        """Public method to generate the Prolog model."""
        initial_prompt = self._build_initial_prompt()
        self.prolog_model = self._caller.call_with_continuation(
            initial_prompt,
            build_continuation=self._build_continuation_prompt,
        )
        self.prolog_model = dedup_lines(self.prolog_model)
        return self.prolog_model

    @classmethod
    def generate_from_content(
        cls,
        content: str,
        bootstrap: str,
        llm_model,
        *,
        example: str = "",
        max_parts: int = 2,
        sleep_seconds: int = 0,
    ) -> str:
        """Generate a guided Prolog model directly from a content string (no file needed).

        Entry point for pipelines that have text in memory (e.g. Neo4j records).

        Args:
            content:       The text to analyse.
            bootstrap:     TBox bootstrap content (frozen ontology).
            llm_model:     Any object with .generate_content(prompt) → response.text.
            example:       Optional gold example .pl content for few-shot guidance.
            max_parts:     Maximum continuation parts.
            sleep_seconds: Pause between parts (0 = no pause, suitable for Ollama).
        """
        # Build a minimal instance to reuse _build_initial_prompt/_build_continuation_prompt
        instance = cls.__new__(cls)
        instance.content = content
        instance.bootstrap = bootstrap
        instance.example = example
        instance._caller = LlmCaller(
            llm_model,
            sleep_seconds=sleep_seconds,
            max_parts=max_parts,
        )

        result = instance._caller.call_with_continuation(
            instance._build_initial_prompt(),
            build_continuation=instance._build_continuation_prompt,
        )
        return dedup_lines(result)
