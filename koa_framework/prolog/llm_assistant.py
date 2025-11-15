import os

import google.generativeai as genai


class LLMPrologQueryAssistant:
    """Auxiliar de consultas em cima de um modelo Prolog usando LLM.

    Inspirado em testes/KOA_LLM_Prolog.ipynb e testes/KOA_LLM_Query_Prolog.ipynb.
    """

    def __init__(self, model_name: str = "gemini-2.0-flash-lite", api_key_env: str = "GOOGLE_API_KEY"):
        self.model_name = model_name
        self.api_key_env = api_key_env
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise ValueError(f"Environment variable {self.api_key_env} must be set with the Gemini API key.")
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(self.model_name)

    def answer_question(self, prolog_model: str, question: str) -> str:
        """Responde em linguagem natural usando o modelo Prolog como contexto."""
        messages = [
            "You are a helpful assistant.",
            "Do not use previous knowledge.",
            f"I will ask questions about the following model:\n{prolog_model}",
            question,
        ]
        response = self.model.generate_content(messages)
        return getattr(response, "text", "") or ""

    def suggest_prolog_query(self, prolog_model: str, question: str) -> str:
        """Gera uma consulta Prolog para responder à pergunta."""
        messages = [
            "You are a helpful assistant.",
            "Do not use previous knowledge.",
            f"Use the following Prolog model:\n{prolog_model}",
            f"Generate the Prolog Query to answer the following question: {question}",
        ]
        response = self.model.generate_content(messages)
        return getattr(response, "text", "") or ""
