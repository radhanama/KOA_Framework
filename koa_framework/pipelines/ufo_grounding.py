"""
UFO Onboarding — Ontological grounding with UFO

Based on new_notebooks/4_KOA_Onboarding_from_UFO.ipynb

Takes bootstrap-guided Prolog models from the guided onboarding step and grounds them
in UFO (Unified Foundational Ontology) concepts:
- Legal moment extraction (Hohfeldian positions)
- Agent and role mapping
- Deterministic ABox generation
- LLM-based clause enrichment (normative/explanatory overlay)
- Predicate inventory for auditability

This module is PURE PYTHON + Gemini LLM calls.
"""

import os
import re
import json
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
except ImportError:
    raise ImportError("google-generativeai is required.")


# ─── Prolog atom / string helpers ───────────────────────────────────────────

_PROLOG_ATOM_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def prolog_atom(s: str, *, fallback: str = "unknown") -> str:
    """Convert free text to a safe Prolog atom (snake_case, lowercase)."""
    if s is None:
        return fallback
    s = str(s).strip()
    if not s:
        return fallback
    if _PROLOG_ATOM_RE.fullmatch(s):
        return s
    try:
        import unicodedata
        s = unicodedata.normalize("NFKD", s)
        s = "".join(ch for ch in s if not unicodedata.combining(ch))
    except Exception:
        pass
    s2 = re.sub(r"[^a-zA-Z0-9_]", "_", s)
    s2 = re.sub(r"_+", "_", s2).strip("_").lower()
    return s2 or fallback


def prolog_string(s: str) -> str:
    """Escape Python string to Prolog double-quoted literal."""
    if s is None:
        s = ""
    s = str(s).replace("\\", "\\\\").replace('"', '\\"')
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    return f'"{s}"'


def _unquote_prolog_string(s: str) -> str:
    if s is None:
        return ""
    s = str(s).strip()
    if len(s) >= 2 and ((s[0] == s[-1] == "'") or (s[0] == s[-1] == '"')):
        return s[1:-1]
    return s


# ─── Normalisation helpers ──────────────────────────────────────────────────

def normalize_action_atom(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s or "unspecified_action"


def normalize_agent_id(name: str) -> str:
    if not name:
        return "unknown_agent"
    s = name.lower()
    s = re.sub(r"[\u2013\u2014\-–—]", " ", s)
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:80] if s else "unknown_agent"


def normalize_key(k: str) -> str:
    if k is None:
        return ""
    k = str(k).strip().lower()
    k = re.sub(r"[\s\-]+", "_", k)
    k = re.sub(r"[^a-z0-9_]", "", k)
    return k


# ─── Prolog parsing utilities ──────────────────────────────────────────────

def _simple_term(term: str) -> str:
    term = term.strip()
    if len(term) >= 2 and term[0] == "'" and term[-1] == "'":
        return term[1:-1].replace("\\'", "'")
    return term


def _split_top_level_commas(s: str) -> List[str]:
    parts = []
    buf = []
    depth = 0
    in_quote = False
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "'" and (i == 0 or s[i - 1] != "\\"):
            in_quote = not in_quote
            buf.append(ch)
        elif not in_quote:
            if ch == "[":
                depth += 1
                buf.append(ch)
            elif ch == "]":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == "," and depth == 0:
                parts.append("".join(buf).strip())
                buf = []
            else:
                buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    if buf:
        parts.append("".join(buf).strip())
    return parts


def _parse_prolog_term(term: str):
    term = term.strip()
    if len(term) >= 2 and term[0] == "'" and term[-1] == "'":
        return term[1:-1].replace("\\'", "'")
    if term.startswith("[") and term.endswith("]"):
        inner = term[1:-1].strip()
        if not inner:
            return []
        items = _split_top_level_commas(inner)
        return [_parse_prolog_term(it) for it in items]
    if re.fullmatch(r"-?\d+(\.\d+)?", term):
        return term
    return term


def iter_prolog_facts(text: str):
    """Iterate Prolog sentences terminated by '.'."""
    buff = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("%"):
            continue
        if s.startswith(":-") or s.startswith("?-"):
            continue
        buff.append(s)
        if s.endswith("."):
            yield " ".join(buff)
            buff = []


def _count_top_level_args(args: str) -> int:
    if args is None:
        return 0
    s = args.strip()
    if not s:
        return 0
    depth = 0
    in_sq = False
    count = 1
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "'" and (i == 0 or s[i - 1] != "\\"):
            in_sq = not in_sq
        elif not in_sq:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                count += 1
        i += 1
    return count


def collect_predicates_from_prolog(text: str) -> List[Tuple[str, int]]:
    cleaned = []
    for line in text.splitlines():
        line = line.split('%', 1)[0]
        cleaned.append(line)
    text2 = '\n'.join(cleaned)
    pat = re.compile(r"\b([a-z][a-z0-9_]+)\s*\(([^\)]*)\)\s*\.")
    preds = []
    for m in pat.finditer(text2):
        name = m.group(1)
        args_str = m.group(2).strip()
        arity = 0 if args_str == '' else (args_str.count(',') + 1)
        preds.append((name, arity))
    return preds


def parse_prolog_contract_model(prolog_text: str) -> dict:
    fact_lines = []
    pred_counts = Counter()
    for sent in iter_prolog_facts(prolog_text):
        s = sent.strip()
        m = re.match(r"^([a-z][a-z0-9_]*)\s*(\((.*)\))?\.\s*$", s)
        if not m:
            fact_lines.append(s)
            continue
        name = m.group(1)
        args = m.group(3)
        arity = 0 if (args is None or args.strip() == "") else _count_top_level_args(args)
        pred_counts[(name, arity)] += 1
        fact_lines.append(s)
    return {
        "predicate_counts": pred_counts,
        "facts": fact_lines,
        "raw_text": prolog_text,
    }


# ─── Metadata / party extraction ───────────────────────────────────────────

def parse_contract_metadata_facts(prolog_text: str):
    if isinstance(prolog_text, dict):
        prolog_text = prolog_text.get("raw_text") or prolog_text.get("prolog_text")
        if not isinstance(prolog_text, str):
            return None, {}
    pattern = re.compile(
        r"contract_metadata\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*(.*?)\s*\)\s*\.",
        re.DOTALL,
    )
    metadata = {}
    contract_id = None
    for m in pattern.finditer(prolog_text):
        cid_raw = m.group(1).strip()
        key_raw = m.group(2).strip()
        val_raw = m.group(3).strip()
        if contract_id is None:
            contract_id = _parse_prolog_term(cid_raw)
        key = _parse_prolog_term(key_raw)
        val = _parse_prolog_term(val_raw)
        metadata[str(key)] = val
    return contract_id, metadata


def parse_contract_clause_facts(prolog_text: str):
    if not isinstance(prolog_text, str):
        prolog_text = prolog_text.get("raw_text") or prolog_text.get("prolog_text") or ""
    out = []
    pattern = re.compile(
        r"\b(?:contract_clause|clause_fact)\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*(.*?)\s*\)\s*\.",
        re.DOTALL,
    )
    for m in pattern.finditer(prolog_text):
        cid = _simple_term(m.group(1))
        clause_id = _simple_term(m.group(2))
        val_raw = m.group(3).strip()
        out.append((cid, clause_id, val_raw))
    return out


def infer_partes_and_roles_pt(prolog_text: str) -> dict:
    _, md = parse_contract_metadata_facts(prolog_text)
    contratante = md.get("contratante")
    if contratante:
        contratante = _unquote_prolog_string(str(contratante))
    contratado = md.get("contratado")
    if contratado:
        contratado = _unquote_prolog_string(str(contratado))
    partes = []
    if contratante:
        partes.append(contratante)
    if contratado:
        partes.append(contratado)
    return {"contratante": contratante, "contratado": contratado, "partes": partes}


# ─── Contract ID derivation ────────────────────────────────────────────────

def derive_contract_id_from_path(p: Path) -> str:
    stem = p.stem.lower()
    m = re.search(r"(\d{3})_(\d{4})", stem)
    if m:
        return f"contract_ocs_{m.group(1)}_{m.group(2)}"
    stem = re.sub(r"[^a-z0-9_]+", "_", stem).strip("_")
    return f"contract_{stem}"


# ─── Deterministic UFO rulesets ─────────────────────────────────────────────

def _mk_clause_instance(contract_id: str, pred_name: str, idx: int) -> str:
    return f"clause_{contract_id}_{pred_name}_{idx}"


def lr_fact(clause_id: str, legal_moment_class: str, bearer: str, action: str) -> str:
    return f"legal_relation_instance({clause_id}, {legal_moment_class}, {bearer}, {action})."


def ruleset_has_party(contract_id, clause_id, args):
    if not args:
        return []
    party = prolog_atom(args[0])
    return [
        f"instance_of({party}, agent).",
        f"party_of_contract({party}, {contract_id}).",
    ]


def ruleset_payment_duty(contract_id, clause_id, args):
    if not args:
        return []
    payer = prolog_atom(args[0])
    return [lr_fact(clause_id, "duty_to_act", payer, "payment")]


def ruleset_customer_obligations(contract_id, clause_id, args):
    return [
        lr_fact(clause_id, "duty_to_act", "service_customer_role", "comply_with_obligations"),
        f"notes({clause_id}, {prolog_string('Customer obligations (contracting party).')}).",
    ]


def ruleset_provider_obligations(contract_id, clause_id, args):
    return [
        lr_fact(clause_id, "duty_to_act", "service_provider_role", "comply_with_obligations"),
        f"notes({clause_id}, {prolog_string('Provider obligations (contracted party).')}).",
    ]


def ruleset_confidentiality(contract_id, clause_id, args):
    return [
        lr_fact(clause_id, "duty_to_act", "service_provider_role", "keep_confidentiality"),
        f"notes({clause_id}, {prolog_string('Confidentiality obligations.')}).",
    ]


def ruleset_ethics_and_integrity(contract_id, clause_id, args):
    return [
        lr_fact(clause_id, "duty_to_act", "service_provider_role", "act_with_integrity"),
        f"notes({clause_id}, {prolog_string('Ethical conduct and integrity obligations.')}).",
    ]


UFO_RULESETS = {
    "has_party": ruleset_has_party,
    "payment_duty": ruleset_payment_duty,
    "customer_obligations": ruleset_customer_obligations,
    "provider_obligations": ruleset_provider_obligations,
    "confidentiality": ruleset_confidentiality,
    "ethics_and_integrity": ruleset_ethics_and_integrity,
}

PREDICATE_TO_RULESET = {
    "has_party": "has_party",
    "pays": "payment_duty",
    "clausula_decima_primeira_obrigacoes_contratante": "customer_obligations",
    "clausula_decima_obrigacoes_contratante": "customer_obligations",
    "clausula_decima_obrigações_contratante": "customer_obligations",
    "clausula_decima_primeira_obrigacoes_contratado": "provider_obligations",
    "clausula_decima_primeira_obrigações_contratado": "provider_obligations",
    "clausula_decima_terceira_sigilo_informacoes": "confidentiality",
    "clausula_decima_terceira_sigilo_das_informacoes": "confidentiality",
    "clausula_decima_segunda_conduta_etica": "ethics_and_integrity",
}

UFO_RULES_BY_PREDICATE = {
    pred: UFO_RULESETS[ruleset]
    for pred, ruleset in PREDICATE_TO_RULESET.items()
    if ruleset in UFO_RULESETS
}

UFO_LEGAL_MOMENTS_ALLOWED = [
    "right_to_action", "right_to_omission",
    "duty_to_act", "duty_to_omit",
    "permission_to_act", "permission_to_omit",
    "no_right_to_action", "no_right_to_omission",
    "power", "subjection", "disability", "immunity",
]

UFO_ROLES_ALLOWED = ["hired_service_provider_role", "service_customer_role"]


# ─── Deterministic ABox generation ─────────────────────────────────────────

def generate_ufo_abox_from_model(
    prolog_text: str,
    preds_counter: Counter,
    contract_id: str,
    agreement_id: str,
) -> str:
    lines = []
    lines.append(f"instance_of({agreement_id}, legal_service_agreement).")
    lines.append("")

    roles = infer_partes_and_roles_pt(prolog_text)
    contratante_txt = roles.get("contratante")
    contratado_txt = roles.get("contratado")

    contr_id = normalize_agent_id(contratante_txt or "contratante")
    contd_id = normalize_agent_id(contratado_txt or "contratado")

    lines.append(f"instance_of({contr_id}, agent).")
    if contratante_txt:
        lines.append(f'agent_label({contr_id}, "{contratante_txt}").')
    lines.append(f"instance_of({contd_id}, agent).")
    if contratado_txt:
        lines.append(f'agent_label({contd_id}, "{contratado_txt}").')
    lines.append(f"plays_role({contr_id}, service_customer_role, {agreement_id}).")
    lines.append(f"plays_role({contd_id}, hired_service_provider_role, {agreement_id}).")
    lines.append("")

    for (pred_name, arity), occ in sorted(preds_counter.items()):
        if arity != 1:
            continue
        if pred_name.startswith("fact_"):
            continue
        for i in range(1, occ + 1):
            clause_inst = _mk_clause_instance(contract_id, pred_name, i)
            lines.append(f"clause_of({clause_inst}, {agreement_id}).")
            if pred_name in UFO_RULES_BY_PREDICATE:
                mapped_facts = UFO_RULES_BY_PREDICATE[pred_name](contract_id, clause_inst, []) or []
                for mf in mapped_facts:
                    lines.append(mf)
            else:
                lines.append(
                    f"% notes({pred_name}/{arity}): Descriptive metadata or structural information."
                )
            lines.append("")

    return "\n".join(lines).strip() + "\n"


# ─── Predicate inventory ───────────────────────────────────────────────────

def generate_koa_predicate_inventory(contract_model_text: str) -> str:
    preds = collect_predicates_from_prolog(contract_model_text)
    counts = Counter(preds)
    lines = [
        "% --- Raw predicate inventory (optional) ---",
        "% koa_predicate(Name, Arity, Occurrences).",
        ":- dynamic koa_predicate/3.\n",
    ]
    for (name, arity), occ in sorted(counts.items(), key=lambda x: (x[0][0], x[0][1])):
        lines.append(f"koa_predicate({name}, {arity}, {occ}).")
    lines.append("\n% End of file")
    return "\n".join(lines)


# ─── Gemini JSON caller ────────────────────────────────────────────────────

def call_gemini_json(model, prompt: str, max_retries: int = 3, sleep_s: float = 5.0) -> dict:
    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = model.generate_content(
                prompt,
                request_options={"timeout": 300},
            )
            text = getattr(resp, "text", None) or ""
            if not text:
                raise ValueError("Gemini returned empty response.")
            m = re.search(r"\{.*\}", text, flags=re.DOTALL)
            json_text = m.group(0) if m else text
            return json.loads(json_text)
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                wait = sleep_s * attempt
                print(f"    ⚠️ Gemini attempt {attempt}/{max_retries} failed: {e}. Retrying in {wait}s...")
                time.sleep(wait)
            else:
                print(f"    ❌ Gemini failed after {max_retries} tries: {last_err}")
                return {}
    return {}


# ─── LLM clause enrichment ─────────────────────────────────────────────────

ALLOWED_REL_TYPES = {
    "duty_to_act", "right_to_action", "duty_to_refrain",
    "right_to_claim", "permission_to_act", "duty_to_pay", "right_to_deduct",
}

ALLOWED_BEARERS = {
    "service_customer_role", "hired_service_provider_role",
    "contract_manager_role", "unknown_role",
}


def extract_contract_clauses(prolog_text: str) -> List[dict]:
    clauses = []
    for fact in iter_prolog_facts(prolog_text):
        if fact.startswith("contract_clause("):
            m = re.match(
                r"contract_clause\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*(.*)\)\s*\.\s*$",
                fact, re.DOTALL,
            )
            if not m:
                continue
            clause_id = _simple_term(m.group(2))
            title = _parse_prolog_term(m.group(3))
            text = _parse_prolog_term(m.group(4))
            clauses.append({
                "id": prolog_atom(clause_id, fallback="unknown_clause"),
                "title": str(title),
                "text": str(text),
            })
    return clauses


def build_clause_enrichment_prompt(
    contract_id: str,
    clauses: List[dict],
    metadata: Optional[dict] = None,
    roles: Optional[dict] = None,
    max_clauses: int = 25,
    max_clause_chars: int = 1800,
) -> str:
    metadata = metadata or {}
    roles = roles or {}
    clauses_sel = clauses[:max_clauses]

    def clip(s, n):
        s = (s or "").strip()
        return s[:n] + "..." if len(s) > n else s

    ctx = []
    ctx.append("Você é um analista jurídico/contratual. Seu objetivo é extrair conhecimento NORMATIVO e EXPLICATIVO de cláusulas contratuais.")
    ctx.append("")
    ctx.append("## Regras de saída (MUITO IMPORTANTE)")
    ctx.append('- Retorne APENAS JSON válido, sem markdown, sem comentários.')
    ctx.append('- Siga o schema exatamente: {"enrichment": [...]} (chave enrichment sempre presente).')
    ctx.append("- Não invente fatos fora do texto; se houver dúvida, prefira notes e deixe relations vazio.")
    ctx.append("")
    ctx.append("## Vocabulário canônico")
    ctx.append("Tipos (type): duty_to_act | right_to_action | duty_to_refrain | right_to_claim | permission_to_act | duty_to_pay | right_to_deduct")
    ctx.append("Papéis (bearer): service_customer_role (Contratante) | hired_service_provider_role (Contratado) | contract_manager_role | unknown_role")
    ctx.append("Ação (action): átomo em snake_case, curto, ex.: pay_multas, provide_guarantee, maintain_insurance.")
    ctx.append("")
    ctx.append("## Contexto do contrato")
    ctx.append(f"- contract_id: {contract_id}")
    for k in ["numero_ocs", "objeto", "lei_aplicavel", "procedimento_licitatorio"]:
        if k in metadata:
            ctx.append(f"- {k}: {clip(str(metadata[k]), 240)}")
    if roles:
        ctx.append("")
        ctx.append("## Papéis inferidos")
        for k, v in roles.items():
            if v:
                ctx.append(f"- {k}: {clip(str(v), 180)}")
    ctx.append("")
    ctx.append("## Cláusulas para análise")
    for c in clauses_sel:
        cid = c.get("id", "")
        title = clip(c.get("title", ""), 200)
        text = clip(c.get("text", ""), max_clause_chars)
        ctx.append(f"\n### clause_id: {cid}")
        if title:
            ctx.append(f"title: {title}")
        ctx.append(f"text: {text}")
    ctx.append("")
    ctx.append("## Tarefa")
    ctx.append("Para CADA cláusula acima, produza:")
    ctx.append('1) notes: 1 a 3 notas curtas resumindo o significado normativo/operacional.')
    ctx.append('2) relations: 0 a 3 relações normativas: {"type":"...","bearer":"...","action":"..."}')
    ctx.append("")
    ctx.append("Retorne JSON no schema especificado.")
    return "\n".join(ctx)


def _safe_list(x):
    if x is None:
        return []
    return x if isinstance(x, list) else [x]


def parse_clause_enrichment_json(llm_json: dict) -> List[dict]:
    if not isinstance(llm_json, dict):
        return []
    items = llm_json.get("enrichment", [])
    if not isinstance(items, list):
        return []
    out = []
    for it in items:
        if not isinstance(it, dict):
            continue
        clause_id = it.get("clause_id") or it.get("clauseId") or it.get("clause")
        if not clause_id:
            continue
        notes = [str(n).strip() for n in _safe_list(it.get("notes")) if str(n).strip()]
        rels_in = _safe_list(it.get("relations"))
        rels = []
        for r in rels_in:
            if not isinstance(r, dict):
                continue
            rtype = str(r.get("type") or r.get("kind") or "").strip()
            bearer = str(r.get("bearer") or r.get("role") or "").strip()
            action = str(r.get("action") or "").strip()
            if not rtype or not bearer or not action:
                continue
            if rtype not in ALLOWED_REL_TYPES:
                notes.append(f"Relação ignorada (type não canônico): {rtype} / {bearer} / {action}")
                continue
            if bearer not in ALLOWED_BEARERS:
                notes.append(f"Relação ignorada (bearer não canônico): {rtype} / {bearer} / {action}")
                continue
            rels.append({"type": rtype, "bearer": bearer, "action": normalize_action_atom(action)})
        out.append({
            "clause_id": prolog_atom(str(clause_id), fallback="unknown_clause"),
            "notes": notes[:3],
            "relations": rels[:3],
        })
    return out


def emit_enrichment_facts(items: List[dict]) -> str:
    lines = []
    for it in items:
        cid = it["clause_id"]
        for n in it.get("notes", []):
            lines.append(f"notes({cid}, {prolog_string(n)}).")
        for r in it.get("relations", []):
            lines.append(f"legal_relation_instance({cid}, {r['type']}, {r['bearer']}, {r['action']}).")
    return "\n".join(lines) + ("\n" if lines else "")


def run_clause_enrichment(
    prolog_text: str,
    contract_id: str,
    model,
    base_text: str = "",
    max_clauses: int = 25,
) -> dict:
    clauses = extract_contract_clauses(prolog_text)
    if not clauses:
        print(f"    ℹ️ No contract_clause/4 facts found for clause enrichment.")
        return {}
    _, md = parse_contract_metadata_facts(prolog_text)
    roles = infer_partes_and_roles_pt(prolog_text)
    prompt = build_clause_enrichment_prompt(
        contract_id=contract_id,
        clauses=clauses,
        metadata=md,
        roles=roles,
        max_clauses=max_clauses,
    )
    if base_text:
        prompt += "\n\n# Ontologia base (excerto)\n" + base_text[:1800]
    return call_gemini_json(model, prompt) or {}


# ─── Helpers for the final model ────────────────────────────────────────────

def _extract_facts_by_predicate(fact_lines: List[str], predicate_name: str) -> List[str]:
    prefix = predicate_name + "("
    return [s for s in fact_lines if s.lstrip().startswith(prefix)]


def _clean_base_ontology_text(base_text: str) -> str:
    return base_text.rstrip() + "\n"


# ─── Main entry point ──────────────────────────────────────────────────────

def build_ufo_model_for_contract(
    contract_prolog_path: Path,
    base_ontology_path: Path,
    gemini_model,
    max_clauses_for_llm: int = 25,
) -> str:
    """
    Generate a .pl combining:
      1) Base UFO ontology
      2) Deterministic ABox (UFO-only)
      3) LLM enrichment (normative/explanatory overlay)
      4) Trace of original contract Prolog facts
      5) Materialised correlations
      6) KOA predicate inventory
    """
    prolog_text = contract_prolog_path.read_text(encoding="utf-8")
    base_text = _clean_base_ontology_text(base_ontology_path.read_text(encoding="utf-8"))

    contract_id = derive_contract_id_from_path(contract_prolog_path)
    agreement_id = f"agreement_{contract_id}"

    contract_model = parse_prolog_contract_model(prolog_text)
    preds_counter = contract_model["predicate_counts"]
    contract_fact_lines = contract_model["facts"]

    # Deterministic ABox
    ufo_abox_text = generate_ufo_abox_from_model(
        prolog_text, preds_counter,
        contract_id=contract_id,
        agreement_id=agreement_id,
    )

    # LLM clause enrichment
    llm_json = run_clause_enrichment(
        prolog_text=prolog_text,
        contract_id=contract_id,
        model=gemini_model,
        base_text=base_text,
        max_clauses=max_clauses_for_llm,
    ) or {}
    llm_items = parse_clause_enrichment_json(llm_json)
    llm_facts_text = emit_enrichment_facts(llm_items)
    llm_fact_lines = parse_prolog_contract_model(llm_facts_text)["facts"] if llm_facts_text.strip() else []

    inventory_text = generate_koa_predicate_inventory(prolog_text)

    # Assemble
    header = [
        "% =====================================================================",
        "% KOA Service Contract Ontology - UFO-only Bootstrapped (with normative LLM overlay + trace)",
        f"% Contrato: {contract_id}",
        "% Gerado automaticamente a partir de:",
        f"%   - Ontologia base: {base_ontology_path.name}",
        f"%   - Modelo Prolog do contrato: {contract_prolog_path.name}",
        "% =====================================================================\n",
    ]

    parts = [
        "\n".join(header),
        "% --- Início da ontologia base (limpa) ---\n",
        base_text,
        "% --- Fim da ontologia base ---\n\n",
        "% --- UFO-only ABox (determinístico) ---\n",
        ufo_abox_text.rstrip() + "\n\n",
    ]

    if llm_facts_text.strip():
        parts.append("% --- LLM enrichment facts (normative + explanatory overlay) ---\n")
        parts.append(llm_facts_text.rstrip() + "\n\n")
    else:
        parts.append("% --- LLM enrichment facts ---\n")
        parts.append("% (Nenhum enrichment materializado.)\n\n")

    parts.append("% --- Rastreio: fatos originais do modelo Prolog do contrato ---\n")
    parts.append("\n".join(contract_fact_lines).rstrip() + "\n\n")

    # Correlations
    corr = []
    corr.extend(_extract_facts_by_predicate(contract_fact_lines, "legal_relation_instance"))
    corr.extend(_extract_facts_by_predicate(llm_fact_lines, "legal_relation_instance"))
    seen = set()
    corr_unique = [s for s in corr if s not in seen and not seen.add(s)]

    parts.append("% --- Correlações (materializadas quando presentes como fatos) ---\n")
    if corr_unique:
        parts.append("\n".join(corr_unique).rstrip() + "\n\n")
    else:
        parts.append("% (Nenhuma correlação 'legal_relation_instance/4' encontrada.)\n\n")

    parts.append("% --- Inventário KOA de predicados (para auditoria) ---\n")
    parts.append(inventory_text.rstrip() + "\n")

    return "".join(parts)
