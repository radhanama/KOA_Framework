import os
from typing import Optional, Union

from .local_llm_adapter import LocalLLMAdapter


class OntologyGenerationAgent:
    """Gera uma ontologia Prolog a partir de um documento de texto.

    Baseado na classe OntologyGenerationAgent em:
    - notebooks/KOA_Onboarding_Gemini.ipynb
    - poc/KOA_Onboarding_Gemini.ipynb
    
    Suporta Ollama (padrão), Gemini API ou LLM local HuggingFace.
    """

    def __init__(
        self, 
        model_name: str = "gemini-2.0-flash-lite", 
        api_key_env: str = "GEMINI_API_KEY",
        use_local_llm: bool = False,
        local_model_name: str = "Qwen/Qwen2.5-7B-Instruct",
        llm_model=None,
    ):
        """
        Inicializa agente de geração de ontologia.
        
        Args:
            model_name: Nome do modelo Gemini (se use_local_llm=False e llm_model=None)
            api_key_env: Variável de ambiente com API key Gemini
            use_local_llm: Se True, usa LLM local em vez de Gemini
            local_model_name: Nome do modelo local HuggingFace
            llm_model: Modelo pré-configurado com interface generate_content(prompt).text
                       Se fornecido, ignora as demais opções.
        """
        self.model_name = model_name
        self.api_key_env = api_key_env
        self.use_local_llm = use_local_llm
        self.local_model_name = local_model_name
        self._model = llm_model  # aceita modelo pré-criado (ex: OllamaModel)
        self._genai = None  # lazy google.generativeai
        
        if llm_model is None and not use_local_llm:
            # Configura Gemini (lazy import)
            api_key = os.environ.get(self.api_key_env) or os.environ.get("GOOGLE_API_KEY")
            if not api_key:
                raise ValueError(f"Environment variable {self.api_key_env} or GOOGLE_API_KEY must be set with the Gemini API key.")
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            self._genai = genai
    
    def _get_model(self):
        """Lazy loading do modelo (pré-criado, Local ou Gemini)."""
        if self._model is None:
            if self.use_local_llm:
                self._model = LocalLLMAdapter(
                    model_name=self.local_model_name,
                    force_cpu=True
                )
            elif self._genai is not None:
                self._model = self._genai.GenerativeModel(self.model_name)
        return self._model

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
        model = self._get_model()
        response = model.generate_content(prompt)
        return getattr(response, "text", "") or ""

    def generate_from_file(self, file_path: str, encoding: str = "utf-8", rich_prompt: bool = True) -> str:
        """Lê um arquivo .txt e devolve o Prolog gerado."""
        with open(file_path, "r", encoding=encoding) as f:
            content = f.read()
        return self.generate_from_text(content, rich_prompt=rich_prompt)


class OntologyGenerator:
    """
    Generator for creating bootstrap ontologies from knowledge representations.
    This class is used by the OntologyBootstrapJob.
    """
    
    def __init__(self):
        pass
    
    def generate_from_knowledge(self, knowledge_content: str) -> str:
        """
        Generate a Turtle (TTL) ontology from a knowledge representation.
        
        This method analyzes the knowledge content (typically in Prolog format)
        and creates an OWL/Turtle schema that defines the structure.
        
        Uses the robust Prolog parser from Notebook 2.
        
        Args:
            knowledge_content: The knowledge representation content
        
        Returns:
            TTL (Turtle) ontology content
        """
        from koa_framework.utils.prolog_parser import PrologParser
        
        # Use robust Prolog parser from Notebook 2
        predicates = PrologParser.extract_predicates(knowledge_content)
        
        # Generate TTL ontology
        ttl_lines = [
            "@prefix : <http://koa.framework/ontology#> .",
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .",
            "@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .",
            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
            "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
            "",
            "<http://koa.framework/ontology> rdf:type owl:Ontology .",
            ""
        ]
        
        # Add classes and properties based on predicates
        for predicate_name, arities in sorted(predicates.items()):
            for arity in sorted(arities):
                if arity == 1:
                    # Unary predicates become classes or datatype properties
                    ttl_lines.append(f":{predicate_name} rdf:type owl:DatatypeProperty ;")
                    ttl_lines.append(f"    rdfs:label \"{predicate_name}\" .")
                    ttl_lines.append("")
                elif arity == 2:
                    # Binary predicates become object properties
                    ttl_lines.append(f":{predicate_name} rdf:type owl:ObjectProperty ;")
                    ttl_lines.append(f"    rdfs:label \"{predicate_name}\" .")
                    ttl_lines.append("")
                else:
                    # Higher arity predicates become classes
                    ttl_lines.append(f":{predicate_name} rdf:type owl:Class ;")
                    ttl_lines.append(f"    rdfs:label \"{predicate_name}\" .")
                    ttl_lines.append("")
        
        return "\n".join(ttl_lines)
