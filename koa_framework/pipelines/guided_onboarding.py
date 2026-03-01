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
import re
import time
from pathlib import Path

try:
    import google.generativeai as genai
except ImportError:
    genai = None  # optional — not needed when using Ollama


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
        self.content = self._read_document()
        self.bootstrap = bootstrap
        self.example = example
        self.prolog_model = None

        self.model_name = model_name
        self.sleep_seconds = sleep_seconds
        self.max_parts = max_parts

        # Use pre-configured model if provided, else create Gemini
        if llm_model is not None:
            self.model = llm_model
        elif genai is not None:
            gemini_api_key = os.environ.get("GOOGLE_API_KEY")
            if not gemini_api_key:
                raise ValueError("Please set the GOOGLE_API_KEY environment variable.")
            genai.configure(api_key=gemini_api_key)
            self.model = genai.GenerativeModel(self.model_name)
        else:
            raise RuntimeError(
                "No LLM model provided and google-generativeai is not installed. "
                "Either pass llm_model= or install google-generativeai."
            )

    def _read_document(self) -> str:
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            print(f"Error reading '{self.file_path}': {e}")
            return ""

    @staticmethod
    def _strip_code_fences(text: str) -> str:
        """Remove ```prolog ... ``` or ``` ... ```"""
        text = re.sub(r"```(?:prolog)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```", "", text)
        return text.strip()

    @staticmethod
    def _dedup_lines_keep_order(text: str) -> str:
        """Simple line-level dedup (works well if the model repeats blocks)."""
        seen = set()
        out_lines = []
        for line in text.splitlines():
            key = line.strip()
            if not key:
                out_lines.append(line)
                continue
            if key in seen:
                continue
            seen.add(key)
            out_lines.append(line)
        return "\n".join(out_lines).strip() + "\n"

    def _build_initial_prompt(self) -> str:
        return f"""
You are a knowledge representation and Prolog expert.
Based on the following ontology definition and the text, generate a formal Prolog model using the output example.
The output must be ONLY Prolog code (no explanations, no markdown fences).
Use the original language of the text for identifiers/labels when applicable.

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

    def _build_continuation_prompt(self, partial_prolog: str) -> str:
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
{partial_prolog}
---

Continue the Prolog model (NEXT PART):
""".strip()

    def _call_llm(self, prompt: str) -> str:
        """Call LLM with retry on rate limits."""
        for attempt in range(5):
            try:
                resp = self.model.generate_content(prompt)
                text = getattr(resp, "text", "") or ""
                return text
            except Exception as e:
                msg = str(e)
                if "429" in msg or "Resource exhausted" in msg:
                    wait = self.sleep_seconds * (attempt + 1)
                    print(f"  ⚠️ Rate limit. Sleeping {wait}s...")
                    time.sleep(wait)
                else:
                    raise
        return ""

    def _generate_model_multi_part(self) -> str:
        parts = []

        # Part 1
        p1 = self._call_llm(self._build_initial_prompt())
        p1 = self._strip_code_fences(p1)
        parts.append(p1)

        # Additional parts
        for i in range(2, self.max_parts + 1):
            time.sleep(self.sleep_seconds)
            so_far = "\n".join(parts).strip()
            cont_prompt = self._build_continuation_prompt(so_far)
            pi = self._call_llm(cont_prompt)
            pi = self._strip_code_fences(pi)

            if len(pi.strip()) < 20:
                break

            parts.append(pi)

        combined = "\n".join(parts).strip()
        combined = self._dedup_lines_keep_order(combined)
        return combined

    def generate_prolog_model(self) -> str:
        """Public method to generate the Prolog model."""
        self.prolog_model = self._generate_model_multi_part()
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
        # Build a temporary agent-like object without file I/O
        instance = cls.__new__(cls)
        instance.content = content
        instance.bootstrap = bootstrap
        instance.example = example
        instance.model = llm_model
        instance.model_name = ""
        instance.sleep_seconds = sleep_seconds
        instance.max_parts = max_parts
        instance.prolog_model = None

        return instance._generate_model_multi_part()
