"""LLM-assisted Prolog query helper — provider-agnostic.

Uses the centralized OllamaModel by default but accepts any object with
a ``generate_content(prompt) → response.text`` interface.
"""

from __future__ import annotations

from typing import Any, Optional

from koa_framework.llm.ollama_model import OllamaModel


class LLMPrologQueryAssistant:
    """Auxiliar de consultas em cima de um modelo Prolog usando LLM.

    Inspirado em testes/KOA_LLM_Prolog.ipynb e testes/KOA_LLM_Query_Prolog.ipynb.
    """

    def __init__(self, model: Optional[Any] = None, model_name: str = "qwen2.5:3b"):
        """
        Parameters
        ----------
        model : optional
            Any object implementing ``generate_content(prompt) → .text``.
            If *None*, an ``OllamaModel(model_name)`` is created.
        model_name : str
            Ollama model tag (used only when *model* is None).
        """
        self.model = model or OllamaModel(model_name=model_name)

    def answer_question(self, prolog_model: str, question: str) -> str:
        """Responde em linguagem natural usando o modelo Prolog como contexto."""
        prompt = (
            "You are a helpful assistant. Do not use previous knowledge.\n"
            f"I will ask questions about the following model:\n{prolog_model}\n\n"
            f"Question: {question}"
        )
        response = self.model.generate_content(prompt)
        return getattr(response, "text", "") or ""

    def suggest_prolog_query(self, prolog_model: str, question: str) -> str:
        """Gera uma consulta Prolog para responder à pergunta."""
        prompt = (
            "You are a helpful assistant. Do not use previous knowledge.\n"
            f"Use the following Prolog model:\n{prolog_model}\n\n"
            f"Generate the Prolog Query to answer the following question: {question}"
        )
        response = self.model.generate_content(prompt)
        return getattr(response, "text", "") or ""
