"""Competency-based enricher for Prolog ontologies.

Provides a lightweight ``CompetencyBasedEnricher`` that uses a Gemini
model to extend Prolog knowledge bases with answers to competency
questions.
"""

from __future__ import annotations

import os
from typing import List

try:  # pragma: no cover
    import google.generativeai as genai
except Exception:  # pragma: no cover
    genai = None


class CompetencyBasedEnricher:
    """Lightweight competency-question enricher for Prolog ontologies.

    Older code expects a `CompetencyBasedEnricher.enrich(base_ontology, questions)`
    method. This implementation is intentionally minimal and keeps behavior
    side-effect free unless `enrich()` is called.
    """

    def __init__(self, model_name: str = "gemini-2.0-flash-lite", api_key_env: str = "GEMINI_API_KEY"):
        self.model_name = model_name
        self.api_key_env = api_key_env
        self._model = None

    def _get_model(self):
        if self._model is None and genai is not None:
            api_key = os.environ.get(self.api_key_env) or os.environ.get("GOOGLE_API_KEY")
            if api_key:
                try:
                    genai.configure(api_key=api_key)
                except Exception:
                    pass
            self._model = genai.GenerativeModel(self.model_name)
        return self._model

    def enrich(self, base_ontology: str, questions: List[str]) -> str:
        if not base_ontology or not questions:
            return base_ontology

        model = self._get_model()
        if model is None:
            return base_ontology

        prompt = (
            "You are a Prolog ontology expert. Given a Prolog knowledge base and a list of "
            "competency questions, extend the knowledge base with any additional rules/facts "
            "needed to answer those questions. Output ONLY Prolog code.\n\n"
            "% Base ontology:\n"
            f"{base_ontology}\n\n"
            "% Competency questions:\n"
            + "\n".join([f"- {q}" for q in questions])
            + "\n\nProlog:\n"
        )
        response = model.generate_content(prompt)
        enriched = getattr(response, "text", "") or ""
        return enriched.strip() or base_ontology

try:  # pragma: no cover
    from koa_framework.graph.competency_enricher import (  # noqa: F401
        CompetencyGraphEnricher,
        CompetencyRelation,
        BaseCompetencyEnricher,
    )
except Exception:  # pragma: no cover
    # Keep import side-effect free for environments without optional deps.
    CompetencyGraphEnricher = None
    CompetencyRelation = None
    BaseCompetencyEnricher = None
