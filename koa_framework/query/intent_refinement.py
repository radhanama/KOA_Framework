import os
from typing import Dict, Any

import google.generativeai as genai
from koa_framework.config import KOAConfig


class IntentRefinementLLM:
    """LLM responsável por fazer o "unpacking" e refino de perguntas do usuário.

    A ideia é transformar uma pergunta em linguagem natural em uma estrutura
    mais explícita, contendo:
      - objetivo
      - entidades relevantes
      - filtros
      - tipo de resposta esperada

    Essa estrutura de intent será consumida pelo HybridQueryEngine.
    """

    def __init__(self, model_name: str = "gemini-2.0-flash-lite", api_key_env: str = "GOOGLE_API_KEY"):
        self.model_name = model_name
        self.api_key_env = api_key_env
        api_key = os.environ.get(self.api_key_env)
        if not api_key:
            raise ValueError(f"Environment variable {self.api_key_env} must be set with the Gemini API key.")
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(self.model_name)

    def refine(self, user_question: str) -> Dict[str, Any]:
        """Retorna uma intent estruturada a partir da pergunta do usuário.

        A estrutura mínima de retorno é um dict com chaves como:
        - "original_question"
        - "goal" (texto curto)
        - "entities" (lista de strings)
        - "filters" (lista de dicts)
        - "expected_answer_type" (ex.: "lista", "valor_unico", "explicacao")
        """
        domain_description = KOAConfig.get_domain_description()
        entity_examples = KOAConfig.get_entity_examples()
        
        system = (
            f"You are an assistant that unpacks and structures user questions "
            f"about {domain_description}. "
            "Return a JSON object only."
        )

        prompt = f"""
{system}

User question:
{user_question}

1. Summarize the main goal of the question.
2. Identify the main entities involved (e.g. {entity_examples}).
3. Identify filters (such as date ranges, ids, specific values, domains).
4. Infer the expected answer type (single value, list of values, explanation).

Return the result as a JSON object with keys:
- original_question
- goal
- entities (array of strings)
- filters (array of objects with keys: field, operator, value)
- expected_answer_type
"""

        response = self.model.generate_content(prompt)
        text = getattr(response, "text", "") or "{}"

        # Como o modelo pode retornar texto extra, tentamos extrair o JSON via heurística simples.
        import json
        import re

        match = re.search(r"\{[\s\S]*\}", text)
        json_str = match.group(0) if match else "{}"
        try:
            data = json.loads(json_str)
        except Exception:
            data = {"original_question": user_question}
        return data
