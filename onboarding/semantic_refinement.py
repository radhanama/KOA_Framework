import os
from typing import Optional

import google.generativeai as genai


class SemanticRefinementAgent:
    """Refina uma ontologia Prolog existente com ajuda de uma LLM.

    Inspirado na classe SemanticRefinementAgent em:
    - notebooks/KOA_Onboarding_Gemini.ipynb
    - poc/KOA_Onboarding_Gemini.ipynb
    """

    def __init__(self, model_name: str = "gemini-2.0-flash-lite", api_key_env: str = "GOOGLE_API_KEY"):
        self.model_name = model_name
        self.api_key_env = api_key_env
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise ValueError(f"Environment variable {self.api_key_env} must be set with the Gemini API key.")
        genai.configure(api_key=api_key)

    def _build_prompt(self, base_ontology: str, requirements: Optional[str] = None) -> str:
        requirements_block = requirements or "Focus on improving structure, adding missing relations and useful helper predicates."
        return f"""
You are a Prolog and knowledge engineering expert.
You will receive an existing Prolog ontology and some high-level semantic requirements.
Your task is to refine and extend the ontology while preserving correctness.

Requirements:
{requirements_block}

Existing ontology:
---
{base_ontology}
---

Return ONLY the refined Prolog code, without explanations.
"""

    def refine(self, base_ontology: str, requirements: Optional[str] = None) -> str:
        if not base_ontology.strip():
            return ""
        prompt = self._build_prompt(base_ontology, requirements=requirements)
        model = genai.GenerativeModel(self.model_name)
        response = model.generate_content(prompt)
        return getattr(response, "text", "") or ""
