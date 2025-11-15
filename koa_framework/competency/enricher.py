import os
from typing import List

import google.generativeai as genai


class CompetencyBasedEnricher:
    """Enriquece uma ontologia Prolog usando perguntas de competência e LLM.

    Ideia baseada nas perguntas de competência usadas nos notebooks KOA.
    """

    def __init__(self, model_name: str = "gemini-2.0-flash-lite", api_key_env: str = "GOOGLE_API_KEY"):
        self.model_name = model_name
        self.api_key_env = api_key_env
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise ValueError(f"Environment variable {self.api_key_env} must be set with the Gemini API key.")
        genai.configure(api_key=api_key)

    def _build_prompt(self, base_ontology: str, questions: List[str]) -> str:
        questions_block = "\n".join(f"- {q}" for q in questions)
        return f"""
You are a Prolog and ontology expert.
You will receive a base Prolog ontology and a list of competency questions.
Your task is to extend and enrich the ontology so that it is able to answer those questions
through facts and rules, without relying on external knowledge.

Competency questions:
{questions_block}

Base ontology:
---
{base_ontology}
---

Return ONLY the extended Prolog ontology (facts + rules), without explanations.
"""

    def enrich(self, base_ontology: str, questions: List[str]) -> str:
        if not base_ontology.strip():
            return ""
        if not questions:
            return base_ontology
        prompt = self._build_prompt(base_ontology, questions)
        model = genai.GenerativeModel(self.model_name)
        response = model.generate_content(prompt)
        return getattr(response, "text", "") or ""
