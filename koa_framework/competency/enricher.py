import os
import sys
from typing import List
from pathlib import Path

import google.generativeai as genai


class CompetencyBasedEnricher:
    """Enriquece uma ontologia Prolog usando perguntas de competência e LLM.

    Ideia baseada nas perguntas de competência usadas nos notebooks KOA.
    Suporta tanto Gemini API quanto LLM local.
    """

    def __init__(
        self, 
        model_name: str = "gemini-2.0-flash-lite", 
        api_key_env: str = "GEMINI_API_KEY",
        use_local_llm: bool = False,
        local_model_name: str = "Qwen/Qwen2.5-7B-Instruct"
    ):
        """
        Inicializa enricher.
        
        Args:
            model_name: Nome do modelo Gemini (se use_local_llm=False)
            api_key_env: Variável de ambiente com API key Gemini
            use_local_llm: Se True, usa LLM local em vez de Gemini
            local_model_name: Nome do modelo local HuggingFace
        """
        self.model_name = model_name
        self.api_key_env = api_key_env
        self.use_local_llm = use_local_llm
        self.local_model_name = local_model_name
        self._model = None
        
        if not use_local_llm:
            # Configura Gemini
            api_key = os.environ.get(self.api_key_env) or os.environ.get("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError(f"Environment variable {self.api_key_env} or GOOGLE_API_KEY must be set with the Gemini API key.")
            genai.configure(api_key=api_key)
    
    def _get_model(self):
        """Lazy loading do modelo (Gemini ou Local)."""
        if self._model is None:
            if self.use_local_llm:
                # Import local adapter
                project_root = Path(__file__).parent.parent.parent.parent
                if str(project_root) not in sys.path:
                    sys.path.insert(0, str(project_root))
                
                from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
                
                self._model = LocalLLMAdapter(
                    model_name=self.local_model_name,
                    force_cpu=True
                )
            else:
                self._model = genai.GenerativeModel(self.model_name)
        return self._model

    def _build_prompt(self, base_ontology: str, questions: List[str]) -> str:
        questions_block = "\n".join(f"- {q}" for q in questions)
        return f"""
You are a Prolog and ontology expert specializing in knowledge representation.
You will receive a base Prolog ontology and a list of competency questions.
Your task is to extend and enrich the ontology so that it is able to answer those questions
through facts and rules, without relying on external knowledge.

Competency questions:
{questions_block}

Base ontology:
---
{base_ontology}
---

Instructions for enrichment:
1. Analyze each competency question and identify what facts or rules are needed to answer it
2. Add new predicates that directly address each question
3. Create inference rules that can derive answers from existing facts
4. Establish semantic links between concepts (e.g., risk categories, contract types, obligations)
5. Add helper predicates for common queries (e.g., contract_involves_risk/2, has_outsourcing/1)
6. Organize with comments indicating which predicates address which questions
7. Ensure all additions are consistent with the existing ontology structure

Return ONLY the extended Prolog ontology (facts + rules), without explanations.
The output should be valid Prolog code ready to be loaded.
"""

    def enrich(self, base_ontology: str, questions: List[str]) -> str:
        if not base_ontology.strip():
            return ""
        if not questions:
            return base_ontology
        prompt = self._build_prompt(base_ontology, questions)
        model = self._get_model()
        response = model.generate_content(prompt)
        return getattr(response, "text", "") or ""
