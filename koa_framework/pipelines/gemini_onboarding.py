"""
Initial Onboarding
TXT → Prolog base models

Based on new_notebooks/1_KOA_Onboarding.ipynb

Supports any LLM with .generate_content(prompt) → response.text
(e.g. OllamaModel, genai.GenerativeModel).
"""

import os
import re
from pathlib import Path
from typing import Optional

try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
    from google.api_core import retry as api_retry
except ImportError:
    genai = None  # optional — not needed when using Ollama


# Marker for continuation
CONTINUE_MARKER = "%% CONTINUE"


def _clean_prolog_text(x: str) -> str:
    """Remove markdown fences if model insists on adding them."""
    if not x:
        return ""
    x = re.sub(r"```(?:prolog|pl|)\s*", "", x, flags=re.I)
    x = x.replace("```", "")
    return x.strip()


def _strip_continue_marker(x: str) -> tuple[str, bool]:
    """
    Remove the %% CONTINUE marker and indicate if it existed.
    Accepts variations with spaces, ensures removal even at end without newline.
    """
    if not x:
        return "", False
    
    hit = CONTINUE_MARKER in x
    x = x.replace(CONTINUE_MARKER, "")
    return x, hit


def _tail_lines(s: str, n: int = 80) -> str:
    """Return last n lines of string"""
    lines = s.splitlines()
    return "\n".join(lines[-n:]) if len(lines) > n else s


def _merge_by_overlap(prev: str, nxt: str, max_overlap_lines: int = 250) -> str:
    """Merge trying to avoid duplication by line overlap."""
    a = _clean_prolog_text(prev)
    b = _clean_prolog_text(nxt)
    
    if not a:
        return (b.strip() + "\n") if b else ""
    if not b:
        return (a.strip() + "\n") if a else ""
    
    a_lines = a.splitlines()
    b_lines = b.splitlines()
    
    max_k = min(len(a_lines), len(b_lines), max_overlap_lines)
    overlap = 0
    for k in range(max_k, 0, -1):
        if a_lines[-k:] == b_lines[:k]:
            overlap = k
            break
    
    merged = a_lines + b_lines[overlap:]
    return "\n".join(merged).strip() + "\n"


def _get_finish_reason(resp) -> str:
    """Extract finish reason from Gemini response"""
    try:
        fr = resp.candidates[0].finish_reason
        return fr.name if hasattr(fr, "name") else str(fr)
    except Exception:
        return ""


class OntologyGenerationAgent:
    """
    Reads TXT file and calls LLM to generate Prolog model.
    Supports multi-part generation to avoid output truncation.

    Accepts any LLM with .generate_content(prompt) → response.text
    (e.g. OllamaModel, genai.GenerativeModel).
    """
    
    def __init__(
        self,
        file_path: str,
        model_name: str = "gemini-2.0-flash-lite",
        max_output_tokens: int = 8192,
        temperature: float = 0.2,
        max_continuation_calls: int = 6,
        llm_model=None,
    ):
        self.file_path = file_path
        self.content = self._read_document()
        self.prolog_ontology = ""
        
        self.model_name = model_name
        self.max_output_tokens = max_output_tokens
        self.temperature = temperature
        self.max_continuation_calls = max_continuation_calls

        # Use pre-configured model if provided, else create Gemini
        if llm_model is not None:
            self._model = llm_model
        elif genai is not None:
            gemini_api_key = os.environ.get("GOOGLE_API_KEY")
            if not gemini_api_key:
                raise ValueError("Please set the GOOGLE_API_KEY environment variable.")
            genai.configure(api_key=gemini_api_key)
            self._model = genai.GenerativeModel(self.model_name)
        else:
            raise RuntimeError(
                "No LLM model provided and google-generativeai is not installed. "
                "Either pass llm_model= or install google-generativeai."
            )
    
    def _read_document(self) -> str:
        """Read contract text file"""
        try:
            with open(self.file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            print(f"Error: The file '{self.file_path}' was not found.")
            return ""
        except Exception as e:
            print(f"Error reading the file: {e}")
            return ""
    
    def _generate_ontology_with_gemini(self) -> str:
        """
        Prompts ALWAYS in English (better model performance)
        Content in Portuguese (from contract)

        Uses self._model which can be any LLM with .generate_content().
        """
        
        prompt_base = f"""
You are a Knowledge Representation expert specializing in Legal Ontologies and Prolog.
Analyze the contract text provided and extract facts into a formal Prolog model.

STRICT RULES:
1. Language: Use Portuguese for all strings, identifiers, and atom values extracted from the contract.
2. Clause-Centric Structure (MANDATORY):
  - Every fact or rule about the contract terms MUST be explicitly associated with a contract clause.
  - Each clause MUST be represented by a normalized clause identifier in Prolog.
  - Group predicates by clause.
3. Clause Naming:
  - Derive clause identifiers from the clause titles in the contract.
  - Normalize clause identifiers using lowercase, underscores, and ASCII characters only.
  - Example: "Cláusula Terceira – Prazo de Vigência" -> clausula_terceira_prazo_vigencia.
4. No Prose:
  - Return ONLY valid Prolog code.
  - Do NOT include markdown, code fences, explanations, or comments.
5. Cleaning and Syntax:
  - Enclose all string literals in single quotes.
  - Escape or normalize special characters to ensure valid Prolog syntax.
  - Ensure predicates are syntactically complete and end with a period (.).
6. Completeness:
  - Do not omit clauses present in the contract.
  - If a clause contains multiple obligations, conditions, or values, represent each as a separate predicate under the same clause identifier.
7. Mandatory Clause Schema:
  - For each clause, define: clause(clause_id, clause_title).
  - All clause-related facts MUST reference the corresponding clause_id as their first argument.
8. Contract Metadata (Global Facts):
  - Extract all basic contract identification data present at the beginning of the text
    (e.g., contract number, OCS number, SAP number, parties, dates, object).
  - Represent these data as global Prolog facts.
  - These facts MUST NOT be associated with any clause identifier.
9. Mandatory Contract Metadata Schema:
  - Define: contract(contract_id).
  - Represent identification data using: contract_metadata(contract_id, key, value).
  - Use normalized keys in lowercase with underscores.
10. Output Limit Handling:
  - Only if you cannot finish the full Prolog model due to output limits, end your response with the single line: {CONTINUE_MARKER}
  - Otherwise, do NOT output {CONTINUE_MARKER}.

Text to analyze:
---
{self.content}
---

Prolog Model:
"""
        
        try:
            model = self._model
            
            full = ""
            prompt = prompt_base
            
            for iteration in range(self.max_continuation_calls):
                print(f"  🔄 LLM call {iteration+1} (prompt: {len(prompt):,} chars)...")
                resp = model.generate_content(prompt)
                part = resp.text or ""
                
                # 1) detect marker
                part_no_marker, has_marker = _strip_continue_marker(part)
                
                # 2) detect real truncation by API (Gemini-specific, safe for others)
                finish_reason = _get_finish_reason(resp)
                hit_max_tokens = ("MAX_TOKENS" in finish_reason)
                
                # decision
                need_continue = has_marker or hit_max_tokens
                
                # merge
                full = _merge_by_overlap(full, part_no_marker)
                
                # log
                print(f"\n--- LLM finish_reason: {finish_reason or 'N/A'} | need_continue: {need_continue} ---\n")
                
                if not need_continue:
                    break
                
                tail = _tail_lines(_clean_prolog_text(full), n=80)
                prompt = (
                    "Continue exactly from where you stopped.\n"
                    "Rules:\n"
                    "- Do NOT repeat or rewrite any previously generated content.\n"
                    "- Continue the Prolog code from the last incomplete predicate or term.\n"
                    "- Return ONLY valid Prolog code.\n"
                    "- Do NOT use markdown, code fences, comments, or explanations.\n"
                    f"- If you reach the output limit again, end with the single line: {CONTINUE_MARKER}\n\n"
                    "Last generated lines (for reference only):\n"
                    f"{tail}\n\n"
                    "Now continue:"
                )
            
            return _clean_prolog_text(full).rstrip() + "\n"
        
        except Exception as e:
            print(f"An error occurred while calling the LLM API: {e}")
            return ""
    
    def generate_prolog_ontology(self):
        """Public method to generate the ontology."""
        self.prolog_ontology = self._generate_ontology_with_gemini()
        return self.prolog_ontology
