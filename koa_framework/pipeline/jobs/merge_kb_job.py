"""KOA Merge KB Job — Merge all pipeline artifacts into a single Prolog KB.

All domain-specific data comes from the Box:
    - artifacts['merge_artifact_files']: list of (label, filename) tuples
    - artifacts['merge_kb_filename']: output filename
    - artifacts['merge_kb_header_lines']: list of header strings

If not present in the Box, sensible defaults are used.
"""

import datetime
import logging
import re
from pathlib import Path
from typing import Dict, Any, List, Tuple

from koa_framework.pipeline import Job
from koa_framework.pipeline.box import Box


# ── Prolog sanitization helpers ──────────────────────────────────────────

def _fix_unquoted_hex_ids(text: str) -> str:
    """Wrap bare hex IDs (8+ hex chars starting with a digit) in single quotes.

    SWI-Prolog parses ``275361424a68b398`` as ``275361424 a 68b398``
    (integer, operator, atom) which causes a syntax error.
    The fix: ``'275361424a68b398'``.
    """
    def _quote(match):
        return match.group(1) + "'" + match.group(2) + "'" + match.group(3)

    text = re.sub(r'(\()([0-9][0-9a-f]{7,})([\s,)])', _quote, text)
    text = re.sub(r'(,\s*)([0-9][0-9a-f]{7,})([\s,)])', _quote, text)
    return text


def _strip_module_declaration(text: str) -> str:
    """Remove :- module(...). blocks so predicates stay in the user module."""
    text = re.sub(r"^:-\s*module\([^)]*\)\.\s*\n?", "", text, flags=re.MULTILINE)
    return text


def _strip_consult_directives(text: str) -> str:
    """Remove :- consult / use_module / ensure_loaded directives.
    Files are already merged, so relative paths would fail at load time."""
    return re.sub(
        r"^:-\s*(consult|use_module|ensure_loaded)\s*\([^)]*\)\.\s*\n?",
        "",
        text,
        flags=re.MULTILINE,
    )


_DROP_LINE_PATTERNS = [
    re.compile(r"^\s*```"),
    re.compile(r"^\s*Prolog Model\s*\(PART\s*\d+\):\s*$", re.IGNORECASE),
    re.compile(r"^\s*Metadata:\s*$", re.IGNORECASE),
    re.compile(r"^\s*Output rules:\s*$", re.IGNORECASE),
    re.compile(r"^\s*GUIDED MODEL \(input\):\s*$", re.IGNORECASE),
]


def _should_drop_line(line: str) -> bool:
    """Return True for known non-Prolog markers leaked from prompts/LLM output."""
    return any(pattern.search(line) for pattern in _DROP_LINE_PATTERNS)


_DIGIT_ATOM_RE = re.compile(r"([,(]\s*)([0-9][A-Za-z0-9_:\-]*)(\s*[,).])")
_NUMERIC_LITERAL_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?$")


def _is_inside_quotes(line: str, index: int) -> bool:
    in_single = False
    in_double = False
    escaped = False
    for i, ch in enumerate(line):
        if i >= index:
            break
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
    return in_single or in_double


def _quote_digit_prefixed_atoms(line: str) -> str:
    """Quote digit-prefixed atoms that are not numeric literals."""
    if not line or line.lstrip().startswith("%"):
        return line

    pieces: List[str] = []
    cursor = 0
    for match in _DIGIT_ATOM_RE.finditer(line):
        token_start = match.start(2)
        token_end = match.end(2)
        token = match.group(2)
        if _NUMERIC_LITERAL_RE.fullmatch(token):
            continue
        if _is_inside_quotes(line, token_start):
            continue
        pieces.append(line[cursor:token_start])
        pieces.append(f"'{token}'")
        cursor = token_end

    if cursor == 0:
        return line
    pieces.append(line[cursor:])
    return "".join(pieces)


def _fix_common_punctuation_glitches(line: str) -> str:
    """Repair frequent malformed tail like: \"text\".)."""
    return line.replace('".).', '").')


def _repair_malformed_fact_line(line: str) -> str:
    """Repair simple malformed facts with one missing closing parenthesis."""
    stripped = line.strip()
    if not stripped or stripped.startswith("%") or not stripped.endswith("."):
        return line

    # Only count parenthesis outside quoted strings.
    balance = _parenthesis_balance_outside_quotes(line)
    if balance == 1:
        return line[:-1] + ")."
    if balance == -1 and stripped.endswith(")."):
        idx = line.rfind(")")
        if idx != -1:
            return line[:idx] + line[idx + 1:]
    return line


def _sanitize_line_level_artifacts(text: str) -> str:
    """Remove prompt-leak lines and repair simple malformed fact lines."""
    sanitized_lines: List[str] = []
    for line in text.splitlines():
        if _should_drop_line(line):
            continue
        line = _fix_common_punctuation_glitches(line)
        line = _quote_digit_prefixed_atoms(line)
        sanitized_lines.append(_repair_malformed_fact_line(line))
    return "\n".join(sanitized_lines)


def _parenthesis_balance_outside_quotes(line: str) -> int:
    """Return (opens-closes) considering only chars outside quoted strings."""
    in_single = False
    in_double = False
    escaped = False
    balance = 0

    for ch in line:
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
        if in_single or in_double:
            continue
        if ch == "(":
            balance += 1
        elif ch == ")":
            balance -= 1

    return balance


def _sanitize_prolog(text: str) -> str:
    """Apply structural sanitization passes to raw Prolog artifact content.

    Only safe, structural operations are applied here:
      - Remove :- module(...) declarations (predicates must stay in user module)
      - Remove :- consult/use_module/ensure_loaded directives (paths break at load)
      - Wrap bare hex IDs in single quotes (prevent SWI-Prolog syntax errors)
    """
    text = _strip_module_declaration(text)
    text = _strip_consult_directives(text)
    text = _fix_unquoted_hex_ids(text)
    text = _sanitize_line_level_artifacts(text)
    return text

logger = logging.getLogger(__name__)

# Defaults — used only when the Box does not provide overrides
_DEFAULT_ARTIFACT_FILES: List[Tuple[str, str]] = [
    ("Bootstrap TBox", "KOA_ontology_bootstrap.pl"),
    ("Guided Models", "KOA_all_guided_models.pl"),
    ("Semantic Requirements (Prolog)", "koa_semantic_requirements.pl"),
    ("Semantic Bridge", "KOA_semantic_ground.pl"),
]

_DEFAULT_KB_FILENAME = "KOA_knowledge_base.pl"

_DEFAULT_HEADER_LINES = [
    "% ============================================",
    "% KOA KNOWLEDGE BASE",
    "% ============================================",
    ":- set_prolog_flag(double_quotes, atom).",
    "",
]


class KoaMergeKBJob(Job):
    """Merge all generated Prolog artifacts into a single KB file.

    Domain-specific configuration is read from the Box at runtime:

    - ``artifacts['merge_artifact_files']`` — which .pl files to merge
    - ``artifacts['merge_kb_filename']``    — output filename
    - ``artifacts['merge_kb_header_lines']``— header comment lines
    - ``artifacts['extra_prolog_files']``   — additional .pl files to include

    If not provided, defaults are used for backward compatibility.
    """

    def __init__(self):
        """Initialize KoaMergeKBJob.
        
        All configuration is read from Box at runtime.
        """
        pass

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        return box.output_dir is not None

    def execute(self, box: Box) -> Box:
        if not box.output_dir:
            raise ValueError("KoaMergeKBJob requires box.output_dir")
        output_dir = Path(box.output_dir)

        # Read domain-specific data from Box (fall back to defaults)
        artifact_files = box.artifacts.get("merge_artifact_files", _DEFAULT_ARTIFACT_FILES)
        kb_filename = box.artifacts.get("merge_kb_filename", _DEFAULT_KB_FILENAME)
        header_lines = box.artifacts.get("merge_kb_header_lines", _DEFAULT_HEADER_LINES)
        self.extra_prolog_files = box.artifacts.get("extra_prolog_files", [])

        merge_result = self._merge_all_artifacts(output_dir, artifact_files, kb_filename, header_lines)
        box.artifacts["merge_result"] = merge_result
        return box

    # ── Merge orchestration ──────────────────────────────────────────────

    def _merge_all_artifacts(
        self,
        output_dir: Path,
        artifact_files: List[Tuple[str, str]],
        kb_filename: str,
        header_lines: List[str],
    ) -> Dict[str, Any]:
        """Merge all Prolog artifacts into a single KB file."""
        logger.info("=" * 70)
        logger.info("🔀 MERGE: Knowledge Base final")
        logger.info("=" * 70)

        merged_kb_path = output_dir / kb_filename
        artifact_paths = self._collect_artifact_paths(output_dir, artifact_files)
        total_lines = self._write_merged_kb(merged_kb_path, artifact_paths, header_lines)

        file_size_kb = merged_kb_path.stat().st_size / 1024
        logger.info(f"  📦 KB Final: {merged_kb_path.name} ({total_lines} linhas, {file_size_kb:.1f} KB)")

        return {
            "final_kb": str(merged_kb_path),
            "total_lines": total_lines,
            "size_kb": file_size_kb,
        }

    # ── Artifact collection ──────────────────────────────────────────────

    def _collect_artifact_paths(
        self,
        output_dir: Path,
        artifact_files: List[Tuple[str, str]],
    ) -> List[Tuple[str, Path]]:
        """Collect all Prolog artifact paths: standard + extras."""
        artifact_paths: List[Tuple[str, Path]] = [
            (label, output_dir / filename)
            for label, filename in artifact_files
        ]
        for label, extra_path_str in self.extra_prolog_files:
            artifact_paths.append((label, Path(extra_path_str)))
        return artifact_paths

    # ── File writing ─────────────────────────────────────────────────────

    @staticmethod
    def _write_merged_kb(
        merged_kb_path: Path,
        artifact_paths: List[Tuple[str, Path]],
        header_lines: List[str],
    ) -> int:
        """Write the merged KB file with header and all artifact sections."""
        total_lines = 0

        with open(merged_kb_path, "w", encoding="utf-8") as merged_file:
            total_lines += _write_kb_header(merged_file, header_lines)

            for label, artifact_path in artifact_paths:
                lines_written = _append_artifact_section(merged_file, label, artifact_path)
                total_lines += lines_written

        return total_lines


def _write_kb_header(output_file, header_lines: List[str]) -> int:
    """Write the KB file header with metadata."""
    lines = list(header_lines) + [
        f"% Generated: {datetime.datetime.now().isoformat()}",
        "",
    ]
    output_file.write("\n".join(lines) + "\n")
    return len(lines)


def _append_artifact_section(output_file, label: str, artifact_path: Path) -> int:
    """Append a single artifact file as a labeled section in the merged KB.

    Sanitization applied before writing:
      - Remove :- module(...) declarations (isolate predicates in named module)
      - Remove :- consult / use_module directives (relative paths break at load)
      - Wrap bare hex IDs in single quotes (prevent syntax errors)
    """
    if not artifact_path.exists():
        logger.warning(f"  ⚠️ {label}: não encontrado ({artifact_path.name})")
        return 0

    content = artifact_path.read_text(encoding="utf-8")
    content = _sanitize_prolog(content)
    content_line_count = len(content.splitlines())

    section_header = f"\n% ── {label} ({artifact_path.name}) ──\n% {content_line_count} linhas\n\n"
    output_file.write(section_header)
    output_file.write(content)
    output_file.write("\n\n")

    logger.info(f"  ✅ {label}: {content_line_count} linhas")
    return content_line_count + 4  # content + section header/footer
