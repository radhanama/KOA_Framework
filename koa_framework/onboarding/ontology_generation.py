import os
from typing import Optional

import google.generativeai as genai


class OntologyGenerationAgent:
    """Gera uma ontologia Prolog a partir de um documento de texto.

    Baseado na classe OntologyGenerationAgent em:
    - notebooks/KOA_Onboarding_Gemini.ipynb
    - poc/KOA_Onboarding_Gemini.ipynb
    """

    def __init__(self, model_name: str = "gemini-2.0-flash-lite", api_key_env: str = "GEMINI_API_KEY"):
        self.model_name = model_name
        self.api_key_env = api_key_env
        # Tenta GEMINI_API_KEY primeiro, depois GOOGLE_API_KEY como fallback
        api_key = os.environ.get(self.api_key_env) or os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError(f"Environment variable {self.api_key_env} or GOOGLE_API_KEY must be set with the Gemini API key.")
        genai.configure(api_key=api_key)

    def _build_prompt_basic(self, content: str) -> str:
        """Prompt básico inspirado na versão mais simples dos notebooks."""
        return f"""
You are a knowledge representation and Prolog expert.
Based on the following contract text, generate a formal Prolog model.

The output should be **only the Prolog code**, without any additional explanatory text.

Text to analyze:
---
{content}
---

Prolog Model:
"""

    def _build_prompt_rich(self, content: str) -> str:
        """Prompt mais rico, inspirado em poc/KOA_Onboarding_Gemini.ipynb."""
        return f"""
You are a knowledge representation and Prolog expert.
Based on the following contract text, generate a formal Prolog model.
The model must be structured into **Facts** and **Rules**, using the following predicates and formats as examples:

-   For the contract: `contrato(contrato_ocs('...'), contrato_sap('...'), partes(...), ...).`
-   For the parties: `bndes(nome('...'), tipo(...), cnpj(...)).` and `tgv_tecnologia(nome(...), ...).`
-   For clauses: `clausula(nome_clausula, item, valor).` or `clausula_sexta :- write(...).`
-   For obligations: `obrigacao(contratado, manutencao_condicoes_habilitacao).`
-   For inference rules: `documento_fiscal_valido(...) :- ...`
-   Use comments to organize the code into sections like: `% Facts about the contract`, `% Facts about the parties`, `% Inference Rules`.

The model should capture:
1.  **Entities:** Contract, BNDES, TGV Tecnologia, Pregão, etc.
2.  **Attributes:** CNPJ, addresses, terms, values, etc.
3.  **Relationships:** The parties of a contract, the annexes of a clause, etc.
4.  **Rules:** Logic about penalties, payments, document validity, etc.

The output should be **only the Prolog code**, without any additional explanatory text.

Text to analyze:
---
{content}
---

Prolog Model:
"""

    def generate_from_text(self, text: str, rich_prompt: bool = True) -> str:
        """Gera o código Prolog a partir de texto bruto."""
        if not text.strip():
            return ""

        prompt = self._build_prompt_rich(text) if rich_prompt else self._build_prompt_basic(text)
        model = genai.GenerativeModel(self.model_name)
        response = model.generate_content(prompt)
        return getattr(response, "text", "") or ""

    def generate_from_file(self, file_path: str, encoding: str = "utf-8", rich_prompt: bool = True) -> str:
        """Lê um arquivo .txt e devolve o Prolog gerado."""
        with open(file_path, "r", encoding=encoding) as f:
            content = f.read()
        return self.generate_from_text(content, rich_prompt=rich_prompt)
