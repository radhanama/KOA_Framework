"""Gerenciador de prompts compostos para LLM.

Prompts são arquivos de texto com duas capacidades:

1. **Includes** — um template pode incorporar fragmentos reutilizáveis:

       {{include:fragment_name}}

   O PromptManager substitui essa tag pelo conteúdo de
   ``fragments/fragment_name.txt`` antes de expandir variáveis.
   Includes são resolvidos recursivamente (fragmentos podem incluir outros).

2. **Variáveis** — substituição via ``.format(**kwargs)``:

       {variavel}

   Fragmentos também podem conter variáveis; elas são resolvidas junto
   com as do template principal.

Estrutura de diretórios recomendada::

    prompts/templates/
        fragments/          ← fragmentos reutilizáveis (NÃO são prompts completos)
            prolog_syntax_rules.txt
            prolog_schema.txt
            prolog_query_examples.txt
            ...
        guided_system.txt   ← usa {{include:prolog_syntax_rules}}
        onboarding_system.txt
        search_generate_system.txt
        ...

Exemplo de template::

    Você é um expert em Prolog.

    {{include:prolog_syntax_rules}}

    ABSTRACT: {abstract}

    OUTPUT:
"""

import re
from pathlib import Path
from typing import Dict, Optional


# Tag pattern: {{include:fragment_name}}
_INCLUDE_RE = re.compile(r"\{\{include:([^}]+)\}\}")


class PromptManager:
    """Gerencia prompts compostos (includes + variáveis) para LLM."""

    def __init__(self, prompts_dir: Optional[Path] = None):
        """
        Args:
            prompts_dir: Diretório raiz dos templates.
                         Se None, usa ``koa_framework/prompts/templates``.
        """
        if prompts_dir is None:
            prompts_dir = Path(__file__).parent / "templates"
        self.prompts_dir = Path(prompts_dir)
        self.fragments_dir = self.prompts_dir / "fragments"
        self._cache: Dict[str, str] = {}

    # ── Public API ───────────────────────────────────────────────────────

    def get_prompt(self, name: str, **kwargs) -> str:
        """Carrega *name*, resolve includes e expande variáveis *kwargs*.

        Args:
            name:     Nome do template (sem extensão).
            **kwargs: Variáveis substituídas via str.format().

        Returns:
            Prompt pronto para envio ao LLM.
        """
        template = self._load_with_includes(name, self.prompts_dir)
        return template.format(**kwargs) if kwargs else template

    def get_fragment(self, name: str, **kwargs) -> str:
        """Carrega apenas um fragmento (de ``fragments/``), com variáveis opcionais."""
        fragment = self._load_with_includes(name, self.fragments_dir)
        return fragment.format(**kwargs) if kwargs else fragment

    def clear_cache(self) -> None:
        """Limpa o cache de templates e fragmentos."""
        self._cache.clear()

    # ── Include resolution ───────────────────────────────────────────────

    def _load_with_includes(self, name: str, base_dir: Path, _stack: tuple = ()) -> str:
        """Load *name* from *base_dir*, resolving {{include:...}} recursively."""
        cache_key = str(base_dir / name)
        if cache_key in self._cache:
            return self._cache[cache_key]

        if name in _stack:
            raise RecursionError(
                f"Circular include detectado: {' → '.join(_stack)} → {name}"
            )

        raw = self._read_file(name, base_dir)
        resolved = self._resolve_includes(raw, _stack + (name,))
        self._cache[cache_key] = resolved
        return resolved

    def _resolve_includes(self, text: str, stack: tuple) -> str:
        """Replace every {{include:X}} tag in *text* with fragment X's content."""
        def _replace(match: re.Match) -> str:
            fragment_name = match.group(1).strip()
            return self._load_with_includes(fragment_name, self.fragments_dir, stack)

        return _INCLUDE_RE.sub(_replace, text)

    # ── File loading ─────────────────────────────────────────────────────

    def _read_file(self, name: str, base_dir: Path) -> str:
        """Read *name*.txt (or .md) from *base_dir*."""
        for ext in (".txt", ".md"):
            path = base_dir / f"{name}{ext}"
            if path.exists():
                return path.read_text(encoding="utf-8")
        raise FileNotFoundError(
            f"Template '{name}' não encontrado em {base_dir}"
        )
