"""LlmCaller — helper de composição para chamadas LLM com retry e multi-part.

Encapsula a lógica compartilhada entre OntologyGenerationAgent e
ModelGenerationAgent:
  - Leitura de arquivo de texto
  - Limpeza de fences markdown
  - Chamada ao LLM com retry em rate-limit
  - Deduplicação de linhas
  - Merge por sobreposição para geração multi-part

Uso:
    caller = LlmCaller(llm_model, sleep_seconds=1, max_parts=3)
    result = caller.call_with_continuation(
        initial_prompt="...",
        build_continuation=lambda so_far: f"Continue: {so_far[-200:]}",
    )
"""

import re
import time
from typing import Callable, Optional


# Marker inserted by the LLM to request continuation
CONTINUE_MARKER = "%% CONTINUE"


# ── Standalone helpers (also used by generate_from_content classmethods) ──

def clean_prolog_text(text: str) -> str:
    """Remove markdown code fences, YAML front matter, and other non-Prolog artifacts from LLM output."""
    if not text:
        return ""
    # Remove markdown code fences
    text = re.sub(r"```(?:prolog|pl|)\s*", "", text, flags=re.I)
    text = text.replace("```", "")
    # Remove YAML front matter (--- ... --- at the start)
    text = re.sub(r"^---+\s*\n", "", text)
    # Remove standalone --- lines (Markdown horizontal rules)
    text = re.sub(r"^---+\s*$", "", text, flags=re.MULTILINE)
    # Remove ==== lines (Markdown section dividers)
    text = re.sub(r"^={3,}\s*$", "", text, flags=re.MULTILINE)
    return text.strip()


def strip_continue_marker(text: str) -> tuple[str, bool]:
    """Remove %% CONTINUE marker; return (cleaned_text, marker_was_present)."""
    if not text:
        return "", False
    hit = CONTINUE_MARKER in text
    text = text.replace(CONTINUE_MARKER, "")
    return text, hit


def dedup_lines(text: str) -> str:
    """Remove duplicate lines while preserving order."""
    seen: set[str] = set()
    out: list[str] = []
    for line in text.splitlines():
        key = line.strip()
        if not key:
            out.append(line)
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(line)
    return "\n".join(out).strip() + "\n"


def merge_by_overlap(prev: str, nxt: str, max_overlap_lines: int = 250) -> str:
    """Merge two Prolog text parts, removing line-level overlap at the seam."""
    a = clean_prolog_text(prev)
    b = clean_prolog_text(nxt)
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
    return "\n".join(a_lines + b_lines[overlap:]).strip() + "\n"


def tail_lines(text: str, n: int = 80) -> str:
    """Return the last *n* lines of *text*."""
    lines = text.splitlines()
    return "\n".join(lines[-n:]) if len(lines) > n else text


def get_finish_reason(response) -> str:
    """Extract finish reason string from a Gemini-style response (safe for others)."""
    try:
        fr = response.candidates[0].finish_reason
        return fr.name if hasattr(fr, "name") else str(fr)
    except Exception:
        return ""


# ── Composition helper ────────────────────────────────────────────────────

class LlmCaller:
    """Encapsula chamadas LLM com retry, limpeza e geração multi-part.

    Attributes:
        llm_model:     Qualquer objeto com .generate_content(prompt) → response.text
        sleep_seconds: Pausa entre partes (0 = sem pausa, ideal para Ollama)
        max_parts:     Número máximo de chamadas (1 = sem continuação)
        retry_max:     Tentativas em caso de rate-limit
    """

    def __init__(
        self,
        llm_model,
        *,
        sleep_seconds: int = 0,
        max_parts: int = 6,
        retry_max: int = 5,
    ):
        self.llm_model = llm_model
        self.sleep_seconds = sleep_seconds
        self.max_parts = max_parts
        self.retry_max = retry_max

    # ── Single call with retry ──────────────────────────────────────────

    def call(self, prompt: str) -> str:
        """Call LLM once, retrying on rate-limit (429 / Resource exhausted)."""
        for attempt in range(self.retry_max):
            try:
                resp = self.llm_model.generate_content(prompt)
                return getattr(resp, "text", "") or ""
            except Exception as exc:
                msg = str(exc)
                if "429" in msg or "Resource exhausted" in msg:
                    wait = self.sleep_seconds * (attempt + 1) or (attempt + 1)
                    print(f"  ⚠️  Rate limit (attempt {attempt+1}). Sleeping {wait}s…")
                    time.sleep(wait)
                else:
                    raise
        return ""

    # ── Multi-part call ─────────────────────────────────────────────────

    def call_with_continuation(
        self,
        initial_prompt: str,
        *,
        build_continuation: Optional[Callable[[str], str]] = None,
    ) -> str:
        """Run multi-part generation with overlap-merge and deduplication.

        Args:
            initial_prompt:     First prompt sent to the LLM.
            build_continuation: Callable(so_far: str) → continuation_prompt.
                                 If None, uses a generic Prolog continuation prompt.

        Returns:
            Clean, deduplicated Prolog text.
        """
        if build_continuation is None:
            build_continuation = _default_continuation

        full = ""
        prompt = initial_prompt

        for iteration in range(self.max_parts):
            if self.sleep_seconds and iteration > 0:
                time.sleep(self.sleep_seconds)

            raw = self.call(prompt)
            part, has_marker = strip_continue_marker(raw)

            # Gemini-specific truncation detection (safe no-op for others)
            finish_reason = get_finish_reason(
                _fake_response_with_finish(raw)  # harmless wrapper
            )
            need_continue = has_marker or ("MAX_TOKENS" in finish_reason)

            full = merge_by_overlap(full, part)

            if not need_continue:
                break

            prompt = build_continuation(full)

        return clean_prolog_text(full).rstrip() + "\n"

    # ── Static helpers exposed for callers ─────────────────────────────

    @staticmethod
    def read_file(path: str) -> str:
        """Read a text file, return empty string on error."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as exc:
            print(f"Error reading '{path}': {exc}")
            return ""


# ── Private helpers ───────────────────────────────────────────────────────

def _default_continuation(so_far: str) -> str:
    tail = tail_lines(clean_prolog_text(so_far), n=80)
    return (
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


class _fake_response_with_finish:
    """Wraps a plain string to look like a Gemini response for finish-reason check."""
    def __init__(self, text: str):
        self.text = text
        self.candidates = []  # get_finish_reason will return "" safely
