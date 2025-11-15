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
You are an expert in semantic alignment and Prolog programming.
Your task is to refine an existing Prolog ontology based on a set of semantic requirements.
Do not simply append the requirements. Instead, demonstrate how they establish
new semantic relationships with the existing model.

Base Ontology:
---
{base_ontology}
---

Semantic Requirements to Integrate:
---
{requirements_block}
---

Instructions:
- Preserve all existing facts and rules that are still valid
- Add new facts and rules that address the semantic requirements
- Create helper predicates that establish connections between concepts
- Organize the code with comments (% Facts, % Rules, % Helper predicates)
- Ensure logical consistency throughout the ontology

Refined Prolog Model:
"""

    def refine(self, base_ontology: str, requirements: Optional[str] = None) -> str:
        if not base_ontology.strip():
            return ""
        prompt = self._build_prompt(base_ontology, requirements=requirements)
        model = genai.GenerativeModel(self.model_name)
        response = model.generate_content(prompt)
        return getattr(response, "text", "") or ""
