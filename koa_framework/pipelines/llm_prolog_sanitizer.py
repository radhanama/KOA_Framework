"""LLM-backed Prolog output sanitizer.

Substitui parsers frágeis (re.sub, startswith, split) por uma abordagem em
duas etapas:

  1. Strip simples e seguro — remove apenas delimitadores exatos (fences markdown,
     linhas ---/===) que nunca são Prolog válido.

  2. Sanitização via LLM — acionada quando o texto contém padrões conhecidos
     que um parser Python não consegue corrigir com segurança (prose leak,
     aspas duplicadas, tipos errados).  O LLM recebe o texto problemático e
     retorna apenas Prolog válido.

Regras de limpeza vêm de:
  KOA_Framework/koa_framework/config/prolog_output_config.yml

IMPORTANTE: Nunca adicione novos re.sub aqui. Se encontrar um novo padrão
de erro do LLM, adicione-o na seção known_llm_errors do YAML acima.
"""

from __future__ import annotations

import re
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Path para o config YAML (relativo a este arquivo)
_CONFIG_PATH = Path(__file__).parent.parent / "config" / "prolog_output_config.yml"


@lru_cache(maxsize=1)
def _load_config() -> dict:
    """Carrega prolog_output_config.yml uma vez e faz cache."""
    try:
        import yaml  # type: ignore
        with open(_CONFIG_PATH, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception as e:
        logger.warning(f"prolog_output_config.yml não carregado: {e}. Usando defaults.")
        return {}


def get_discontiguous_predicates() -> list[tuple[str, int]]:
    """Retorna lista de (nome, aridade) para declarações :- discontiguous.

    Fonte única: prolog_output_config.yml → discontiguous_predicates.
    O tbox_bootstrap.py deve chamar esta função ao invés de manter a lista
    hardcoded.
    """
    cfg = _load_config()
    entries = cfg.get("discontiguous_predicates", [])
    result = []
    for entry in entries:
        if isinstance(entry, list) and len(entry) == 2:
            result.append((str(entry[0]), int(entry[1])))
    return result


def get_agent_config() -> dict:
    """Retorna a seção 'agent' do config (prefixos ReAct, stopwords, etc.)."""
    return _load_config().get("agent", {})


def get_search_stopwords() -> set[str]:
    """Retorna stopwords para extração de termos de busca.

    Fonte: prolog_output_config.yml → agent → search_stopwords.
    Para adicionar stopwords, edite o YAML — nunca hardcode aqui.
    """
    words = get_agent_config().get("search_stopwords", [])
    return set(str(w) for w in words)


def get_react_prefixes(key: str) -> list[str]:
    """Retorna lista de prefixos para um tipo de linha ReAct (ex: 'thought_prefixes').

    Args:
        key: 'thought_prefixes', 'action_prefixes', or 'answer_skip_prefixes'
    """
    return [str(p).upper() for p in get_agent_config().get(key, [])]


def get_forbidden_predicates() -> list[str]:
    """Retorna lista de nomes de predicados proibidos.

    Fonte: prolog_output_config.yml → forbidden_predicates[].name
    """
    cfg = _load_config()
    return [p["name"] for p in cfg.get("forbidden_predicates", []) if "name" in p]


def get_allowed_predicate_names() -> set[str]:
    """Retorna conjunto de nomes de predicados permitidos.

    Fonte: prolog_output_config.yml → allowed_predicates → cada grupo → [].name
    """
    cfg = _load_config()
    names: set[str] = set()
    for group in cfg.get("allowed_predicates", {}).values():
        if isinstance(group, list):
            for pred in group:
                if isinstance(pred, dict) and "name" in pred:
                    names.add(pred["name"])
    return names


def _needs_llm_sanitize(text: str) -> bool:
    """Detecta se o texto precisa de sanitização via LLM.

    Usa apenas verificações de alto nível — sem tentar parsear o Prolog.
    """
    cfg = _load_config()
    errors = cfg.get("known_llm_errors", {})
    trigger_names = cfg.get("sanitizer", {}).get("trigger_on", [])

    for name in trigger_names:
        err = errors.get(name, {})
        pattern = err.get("pattern")
        examples = err.get("examples", [])

        if pattern:
            try:
                if re.search(pattern, text, re.MULTILINE):
                    logger.debug(f"Sanitizer trigger: {name} (pattern match)")
                    return True
            except re.error:
                pass  # padrão inválido no config — ignorar silenciosamente

        for ex in examples:
            if ex in text:
                logger.debug(f"Sanitizer trigger: {name} (example: {ex!r})")
                return True

    return False


def _strip_safe(text: str) -> str:
    """Remove apenas delimitadores exatos que nunca são Prolog válido.

    Operações aqui devem ser 100% seguras — sem risco de remover código Prolog legítimo.
    Erros mais complexos (prose leak, tipos errados) ficam para o LLM.
    """
    if not text:
        return ""
    # Markdown code fences — nunca são Prolog
    text = text.replace("```prolog", "").replace("```pl", "").replace("```", "")
    # Linhas --- sozinhas (YAML frontmatter / Markdown HR)
    text = re.sub(r"^-{3,}\s*$", "", text, flags=re.MULTILINE)
    # Linhas === sozinhas (Markdown section divider)
    text = re.sub(r"^={3,}\s*$", "", text, flags=re.MULTILINE)
    return text.strip()


def _llm_sanitize(text: str, llm_model: Any) -> str:
    """Usa o LLM para corrigir erros que parser Python não resolve com segurança."""
    cfg = _load_config()
    sanitizer_cfg = cfg.get("sanitizer", {})
    system_prompt = sanitizer_cfg.get("system_prompt", "Fix the Prolog code.")
    fix_instructions = sanitizer_cfg.get("fix_instructions", "")

    prompt = f"""{system_prompt}

{fix_instructions}

PROLOG COM ERROS:
---
{text}
---

PROLOG CORRIGIDO (apenas código, sem explicação):"""

    try:
        response = llm_model.generate_content(prompt)
        result = getattr(response, "text", None) or str(response)
        # Apenas strip safe no resultado do sanitizer — evitar loop infinito
        return _strip_safe(result)
    except Exception as e:
        logger.warning(f"LLM sanitizer falhou: {e}. Retornando texto com strip simples.")
        return _strip_safe(text)


def sanitize_prolog_output(
    text: str,
    llm_model: Optional[Any] = None,
    force_llm: bool = False,
) -> str:
    """Ponto de entrada principal para sanitização de output Prolog do LLM.

    Etapa 1 (sempre): strip de delimitadores seguros.
    Etapa 2 (condicional): LLM sanitizer se padrões problemáticos detectados
                           e llm_model disponível.

    Args:
        text:       Output bruto do LLM.
        llm_model:  Modelo LLM para sanitização (opcional). Se None, apenas
                    strip simples é aplicado.
        force_llm:  Força passagem pelo LLM mesmo sem triggers detectados.

    Returns:
        Texto Prolog limpo.
    """
    if not text:
        return ""

    # Etapa 1: strip seguro sempre
    cleaned = _strip_safe(text)

    # Etapa 2: LLM sanitizer se necessário e disponível
    if llm_model is not None and (force_llm or _needs_llm_sanitize(cleaned)):
        logger.info("🧹 Acionando LLM sanitizer para corrigir output Prolog...")
        cleaned = _llm_sanitize(cleaned, llm_model)

    return cleaned
