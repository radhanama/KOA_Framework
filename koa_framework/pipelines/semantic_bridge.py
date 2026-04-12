"""
Semantic Ground Bootstrapping — deterministic lexical bridge
between semantic requirements (Prolog) and domain knowledge models.

Based on new_notebooks/6_KOA_Semantic_Ground_Bootstrapping.ipynb

Pipeline:
  1. Parse semantic requirements .pl  (question frames, concepts, intents)
  2. Parse knowledge model .pl  (clause_of, clause_extracted_text, koa_predicate)
  3. Tokenise & score: intent→clause, question→clause, concept→clause
  4. Emit KOA_semantic_ground.pl  (bridge facts + normative rules)
"""

import datetime
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set, Tuple

# ---------------------------------------------------------------------------
# Prolog fact parser
# ---------------------------------------------------------------------------
_fact_re = re.compile(r"^\s*([a-zA-Z_][\w]*)\s*\((.*)\)\s*\.\s*$")


def iter_prolog_facts_from_text(text: str):
    """Yield (predicate, args_str, raw_line) for each fact in text."""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("%") or line.startswith(":-"):
            continue
        m = _fact_re.match(line)
        if not m:
            continue
        yield m.group(1), m.group(2).strip(), line


def split_args(args_str: str) -> List[str]:
    """Split Prolog args respecting quotes and nested parens."""
    args: List[str] = []
    buf: List[str] = []
    depth = 0
    in_squote = False
    in_dquote = False

    for ch in args_str:
        if ch == "'" and not in_dquote:
            in_squote = not in_squote
            buf.append(ch)
        elif ch == '"' and not in_squote:
            in_dquote = not in_dquote
            buf.append(ch)
        elif not in_squote and not in_dquote:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == "," and depth == 0:
                args.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        else:
            buf.append(ch)

    if buf:
        args.append("".join(buf).strip())
    return args


def unquote_atom(a: str) -> str:
    a = a.strip()
    if len(a) >= 2 and ((a[0] == a[-1] == "'") or (a[0] == a[-1] == '"')):
        return a[1:-1]
    return a


# ---------------------------------------------------------------------------
# Text normalisation & tokenisation
# ---------------------------------------------------------------------------
def normalize_text(s: str) -> str:
    s = unquote_atom(s).lower()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s


_token_re = re.compile(r"[a-z0-9_]+", re.IGNORECASE)


def tokens(s: str) -> Set[str]:
    return set(_token_re.findall(normalize_text(s)))


# ---------------------------------------------------------------------------
# Load requirements from Prolog
# ---------------------------------------------------------------------------
def load_requirements(req_text: str) -> dict:
    """Parse semantic requirements .pl into dicts."""
    qf_intent: Dict[str, str] = {}
    qf_question: Dict[str, str] = {}
    concept_label: Dict[str, str] = {}
    concept_def: Dict[str, str] = {}

    for pred, args_str, _line in iter_prolog_facts_from_text(req_text):
        args = split_args(args_str)

        if pred == "frame_intent" and len(args) == 2:
            qf_intent[unquote_atom(args[0])] = unquote_atom(args[1])
        elif pred == "frame_question" and len(args) == 2:
            qf_question[unquote_atom(args[0])] = unquote_atom(args[1])
        elif pred == "concept_label" and len(args) == 2:
            concept_label[unquote_atom(args[0])] = unquote_atom(args[1])
        elif pred == "concept_definition" and len(args) == 2:
            concept_def[unquote_atom(args[0])] = unquote_atom(args[1])

    return {
        "qf_intent": qf_intent,
        "qf_question": qf_question,
        "concept_label": concept_label,
        "concept_def": concept_def,
    }


# ---------------------------------------------------------------------------
# Load clauses from a Prolog knowledge model
# ---------------------------------------------------------------------------
@dataclass
class Clause:
    clause_id: str
    clause_tokens: Set[str]
    text: str
    text_tokens: Set[str]


def _clause_tokens_from_id(clause_id: str) -> Set[str]:
    """Extract tokens from clause identifier."""
    # strip common prefixes
    stripped = re.sub(r"^clause_\w+_\d+_", "", clause_id)
    return tokens(stripped)


def load_model_clauses(model_text: str) -> Tuple[List[Clause], str]:
    """Parse a Prolog knowledge model for clauses and document id.

    Works with any domain model that defines ``clause_of/2``,
    ``clause_extracted_text/2``, or ``clause/2`` predicates.
    """
    clause_of: Dict[str, Set[str]] = defaultdict(set)
    clause_text_map: Dict[str, str] = {}
    document_id = None

    for pred, args_str, _line in iter_prolog_facts_from_text(model_text):
        args = split_args(args_str)

        if pred == "clause_of" and len(args) == 2:
            cid = unquote_atom(args[0])
            agr = unquote_atom(args[1])
            clause_of[agr].add(cid)

        elif pred == "clause_extracted_text" and len(args) == 2:
            cid = unquote_atom(args[0])
            txt = unquote_atom(args[1])
            clause_text_map[cid] = txt

        # clause(Id, Text) — common in generated models
        elif pred == "clause" and len(args) >= 2:
            cid = unquote_atom(args[0])
            txt = unquote_atom(args[1])
            # append text (same clause id may appear multiple times)
            if cid in clause_text_map:
                clause_text_map[cid] += " " + txt
            else:
                clause_text_map[cid] = txt

        elif pred == "instance_of" and len(args) == 2:
            if args[1] in ("legal_service_agreement", "service_agreement", "agreement", "document"):
                document_id = unquote_atom(args[0])

    if document_id is None:
        document_id = "Document"

    # collect all clause ids
    all_clause_ids: Set[str] = set()
    for cids in clause_of.values():
        all_clause_ids |= cids

    # Also include clause ids that have extracted text or from clause/2
    all_clause_ids |= set(clause_text_map.keys())

    clauses = []
    for cid in sorted(all_clause_ids):
        txt = clause_text_map.get(cid, "")
        clauses.append(Clause(
            clause_id=cid,
            clause_tokens=_clause_tokens_from_id(cid),
            text=txt,
            text_tokens=tokens(txt) if txt else set(),
        ))

    return clauses, document_id


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------
# Default intent synonyms — empty by default.
# Domain-specific synonyms can be injected via build_semantic_ground().
INTENT_SYNONYMS: Dict[str, Set[str]] = {}


def tokens_for_intent(intent: str, intent_synonyms: Dict[str, Set[str]] | None = None) -> Set[str]:
    base = tokens(intent)
    synonyms = intent_synonyms or INTENT_SYNONYMS
    syn = synonyms.get(intent, set())
    return base | syn


def score_match(query_tokens: Set[str], clause: Clause) -> float:
    if not query_tokens:
        return 0.0
    id_overlap = len(query_tokens & clause.clause_tokens)
    text_overlap = len(query_tokens & clause.text_tokens)
    return 2.0 * id_overlap + 1.0 * text_overlap


def top_k_clauses(
    query_tokens: Set[str],
    clauses: List[Clause],
    k: int = 8,
    min_score: float = 1.0,
) -> List[Tuple[str, float]]:
    scored = []
    for c in clauses:
        s = score_match(query_tokens, c)
        if s >= min_score:
            scored.append((c.clause_id, s))
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored[:k]


# ---------------------------------------------------------------------------
# Bridge generation
# ---------------------------------------------------------------------------
def _prolog_atom(s: str) -> str:
    if re.fullmatch(r"[a-z][a-z0-9_]*", s):
        return s
    s2 = s.replace("'", "\\'")
    return f"'{s2}'"


def _prolog_float(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".")


def _infer_concept_role(label: str) -> str:
    """Infer a concept role from its label.

    Uses a heuristic based on common keywords in multiple languages.
    Returns a role string such as 'risk', 'protected_asset', etc.
    """
    s = (label or "").strip().lower()
    # Risk-related
    if any(kw in s for kw in ("risco", "risk")):
        return "risk"
    # Classification/criticality
    if any(kw in s for kw in ("criticidade", "classificação", "classificacao", "classification", "criticality")):
        return "classification"
    # Information/data assets
    if any(kw in s for kw in ("informação", "informacao", "dados", "information", "data")):
        return "protected_asset"
    # Process
    if any(kw in s for kw in ("processo", "process")):
        return "process"
    # Control/measure
    if any(kw in s for kw in ("controle", "control", "medida", "measure")):
        return "control"
    return "other"


def build_semantic_ground(
    requirements_text: str,
    model_text: str,
    model_name: str = "",
    requirements_name: str = "",
    top_k_per_intent: int = 10,
    top_k_per_qf: int = 8,
    top_k_per_concept: int = 8,
    intent_synonyms: Dict[str, Set[str]] | None = None,
) -> str:
    """
    Build KOA_semantic_ground.pl from requirements + knowledge model.

    Args:
        intent_synonyms: Optional domain-specific intent→synonym mapping.
            When omitted, only base tokens from the intent name are used.

    Returns the Prolog text.
    """
    reqs = load_requirements(requirements_text)
    qf_intent = reqs["qf_intent"]
    qf_question = reqs["qf_question"]
    concept_label = reqs["concept_label"]
    concept_def = reqs["concept_def"]

    clauses, document_id = load_model_clauses(model_text)

    # ---------- scoring ----------
    bridge_intent_clause: List[Tuple[str, str, float]] = []
    bridge_qf_clause: List[Tuple[str, str, float]] = []
    bridge_concept_clause: List[Tuple[str, str, float]] = []

    # 1) Intent → clauses
    for intent in sorted(set(qf_intent.values())):
        qt = tokens_for_intent(intent, intent_synonyms)
        for clause_id, s in top_k_clauses(qt, clauses, k=top_k_per_intent):
            bridge_intent_clause.append((intent, clause_id, s))

    # 2) Question frame → clauses
    for qf_id, intent in qf_intent.items():
        qt = tokens_for_intent(intent, intent_synonyms)
        q = qf_question.get(qf_id, "")
        qt |= tokens(q)
        for clause_id, s in top_k_clauses(qt, clauses, k=top_k_per_qf):
            bridge_qf_clause.append((qf_id, clause_id, s))

    # 3) Concept → clauses
    for c_id, label in concept_label.items():
        qt = tokens(label)
        if c_id in concept_def:
            qt |= tokens(concept_def[c_id])
        for clause_id, s in top_k_clauses(qt, clauses, k=top_k_per_concept):
            bridge_concept_clause.append((c_id, clause_id, s))

    # ---------- concept roles ----------
    concept_role = {c_id: _infer_concept_role(label) for c_id, label in concept_label.items()}

    # ---------- emit Prolog ----------
    lines: List[str] = []
    lines.append("% =====================================================================")
    lines.append("% KOA Semantic Ground - ponte semântica (requisitos <-> modelo)")
    lines.append(f"% Gerado em: {datetime.datetime.utcnow().isoformat()}Z")
    lines.append("% Arquivos de entrada:")
    if model_name:
        lines.append(f"%   - {model_name}")
    if requirements_name:
        lines.append(f"%   - {requirements_name}")
    lines.append("% =====================================================================")
    lines.append("")

    # Bridge facts
    lines.append("% --- Fatos de ponte ---")
    lines.append("% semantic_bridge_intent_clause(Intent, ClauseId, Score).")
    for intent, cid, s in bridge_intent_clause:
        lines.append(f"semantic_bridge_intent_clause({_prolog_atom(intent)}, {_prolog_atom(cid)}, {_prolog_float(s)}).")

    lines.append("")
    lines.append("% semantic_bridge_question_clause(QFId, ClauseId, Score).")
    for qf_id, cid, s in bridge_qf_clause:
        lines.append(f"semantic_bridge_question_clause({_prolog_atom(qf_id)}, {_prolog_atom(cid)}, {_prolog_float(s)}).")

    lines.append("")
    lines.append("% semantic_bridge_concept_clause(ConceptId, ClauseId, Score).")
    for c_id, cid, s in bridge_concept_clause:
        lines.append(f"semantic_bridge_concept_clause({_prolog_atom(c_id)}, {_prolog_atom(cid)}, {_prolog_float(s)}).")

    # Utility rules
    lines.append("")
    lines.append("% --- Regras utilitárias (top-1 por score) ---")
    lines.append("best_clause_for_intent(I, C, S) :- semantic_bridge_intent_clause(I, C, S), "
                 "\\+ (semantic_bridge_intent_clause(I, _, S2), S2 > S).")
    lines.append("best_clause_for_question(QF, C, S) :- semantic_bridge_question_clause(QF, C, S), "
                 "\\+ (semantic_bridge_question_clause(QF, _, S2), S2 > S).")
    lines.append("best_clause_for_concept(K, C, S) :- semantic_bridge_concept_clause(K, C, S), "
                 "\\+ (semantic_bridge_concept_clause(K, _, S2), S2 > S).")

    lines.append("")
    lines.append("% clause_text_for_bridge(ClauseId, Text) usa clause_extracted_text/2 quando existir.")
    lines.append("clause_text_for_bridge(C, T) :- clause_extracted_text(C, T), !.")
    lines.append('clause_text_for_bridge(_, "").')

    lines.append("")
    lines.append("% answer_question_frame(QFId, ClauseId, Score, ClauseText).")
    lines.append("answer_question_frame(QF, C, S, T) :- best_clause_for_question(QF, C, S), clause_text_for_bridge(C, T).")
    lines.append("% answer_intent(Intent, ClauseId, Score, ClauseText).")
    lines.append("answer_intent(I, C, S, T) :- best_clause_for_intent(I, C, S), clause_text_for_bridge(C, T).")

    # Concept roles
    lines.append("")
    lines.append("% --- Papel dos conceitos ---")
    lines.append("% concept_role(ConceptId, Role).  % risk|protected_asset|classification|process|control|other")
    for c_id, role in concept_role.items():
        lines.append(f"concept_role({_prolog_atom(c_id)}, {_prolog_atom(role)}).")

    # Normative layer stub
    lines.append("")
    lines.append("% --- Normative State (stub) ---")
    lines.append("% Regras de satisfação e criticidade devem ser editadas conforme política institucional.")
    lines.append("% satisfied(Req) :- question_requires(QF, Req), best_clause_for_question(QF, _, S), requirement_threshold(Req, T), S >= T.")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Multi-document orchestrator
# ---------------------------------------------------------------------------
def run_semantic_ground(
    requirements_pl_path: str,
    model_pl_paths: List[str],
    output_dir: str,
    *,
    inline_requirements: bool = False,
    include_model_consult: bool = False,
) -> List[str]:
    """
    Run semantic ground bootstrapping for all knowledge models.

    For each model, generates KOA_semantic_ground_{model_id}.pl

    Returns list of generated file paths.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    req_path = Path(requirements_pl_path)
    req_text = req_path.read_text(encoding="utf-8", errors="ignore")

    generated: List[str] = []

    for mp in model_pl_paths:
        mp_path = Path(mp)
        print(f"    📄 Ground for: {mp_path.name}")

        model_text = mp_path.read_text(encoding="utf-8", errors="ignore")

        ground_text = build_semantic_ground(
            requirements_text=req_text,
            model_text=model_text,
            model_name=mp_path.name,
            requirements_name=req_path.name,
        )

        # Keep semantic ground files lightweight for large runs.
        # Requirements/model content is merged separately in the final KB.
        parts: List[str] = []
        if inline_requirements:
            parts.append(req_text.rstrip())
        if include_model_consult:
            parts.append(f":- consult('{mp_path.name}').")
        parts.append(ground_text.rstrip())
        full_text = "\n\n".join(part for part in parts if part) + "\n"

        # derive model id for filename
        model_id = _derive_model_id(mp_path.stem)
        out_name = f"KOA_semantic_ground_{model_id}.pl"
        out_path = out / out_name

        out_path.write_text(full_text, encoding="utf-8")
        print(f"    ✅ Saved: {out_name} ({len(full_text):,} chars)")
        generated.append(str(out_path))

    return generated


def _derive_model_id(filename_stem: str) -> str:
    """Derive model ID from filename stem."""
    # Try common patterns (OCS contracts, etc.)
    match = re.search(r"OCS[_\s]*(\d+)[_\s]*(\d{4})", filename_stem, re.I)
    if match:
        number, year = match.groups()
        return f"ocs_{number}_{year}"

    match2 = re.search(r"ocs_(\d+_\d{4})", filename_stem, re.I)
    if match2:
        return f"ocs_{match2.group(1)}"

    # Fallback: sanitize the filename
    cid = filename_stem.lower()
    cid = re.sub(r"[^a-z0-9]+", "_", cid).strip("_")
    return cid
