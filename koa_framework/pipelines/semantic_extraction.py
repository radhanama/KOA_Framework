"""
Semantic Unpacking — LLM-based semantic extraction
from free text into canonical JSON, then normalised YAML + Prolog.

Supports any LLM with .generate_content(prompt) → response.text
(e.g. OllamaModel, genai.GenerativeModel).

Based on new_notebooks/5_KOA_Semantic_Unpacking.ipynb

Pipeline:
  1. Chunk the free-text input
  2. For each chunk, call LLM with a canonical JSON schema
  3. Validate with jsonschema, auto-fix once if needed
  4. Merge & normalise (stable IDs, dedup)
  5. Export JSON, YAML, Prolog
"""

import datetime
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List

import yaml

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None  # graceful degradation

try:
    import google.generativeai as genai
except ImportError:
    genai = None  # optional — not needed when using Ollama

# ---------------------------------------------------------------------------
# Canonical JSON Schema (from Notebook 5)
# ---------------------------------------------------------------------------
SCHEMA_CANONICAL: Dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": [
        "doc_meta", "concepts", "entities", "relations",
        "constraints", "taxonomies", "decision_rules", "question_frames",
    ],
    "properties": {
        "doc_meta": {
            "type": "object",
            "required": ["language", "source_id"],
            "properties": {
                "language": {"type": "string"},
                "domain_hint": {"type": ["string", "null"]},
                "source_id": {"type": "string"},
            },
            "additionalProperties": True,
        },
        "concepts":       {"type": "array", "items": {"$ref": "#/$defs/concept"}},
        "entities":       {"type": "array", "items": {"$ref": "#/$defs/entity"}},
        "relations":      {"type": "array", "items": {"$ref": "#/$defs/relation"}},
        "constraints":    {"type": "array", "items": {"$ref": "#/$defs/constraint"}},
        "taxonomies":     {"type": "array", "items": {"$ref": "#/$defs/taxonomy"}},
        "decision_rules": {"type": "array", "items": {"$ref": "#/$defs/decision_rule"}},
        "question_frames":{"type": "array", "items": {"$ref": "#/$defs/question_frame"}},
    },
    "$defs": {
        "evidence": {
            "type": "object",
            "required": ["quote", "loc"],
            "properties": {
                "quote": {"type": "string"},
                "loc":   {"type": "string"},
            },
            "additionalProperties": True,
        },
        "concept": {
            "type": "object",
            "required": ["id", "label", "definition", "aliases", "evidence"],
            "properties": {
                "id":         {"type": "string"},
                "label":      {"type": "string"},
                "definition": {"type": "string"},
                "aliases":    {"type": "array", "items": {"type": "string"}},
                "evidence":   {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
        "entity": {
            "type": "object",
            "required": ["id", "label", "entity_type", "aliases", "evidence"],
            "properties": {
                "id":          {"type": "string"},
                "label":       {"type": "string"},
                "entity_type": {"type": "string"},
                "aliases":     {"type": "array", "items": {"type": "string"}},
                "evidence":    {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
        "relation": {
            "type": "object",
            "required": ["id", "predicate", "arguments", "polarity", "evidence"],
            "properties": {
                "id":        {"type": "string"},
                "predicate": {"type": "string"},
                "arguments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["role", "ref"],
                        "properties": {"role": {"type": "string"}, "ref": {"type": "string"}},
                        "additionalProperties": True,
                    },
                    "minItems": 2,
                },
                "polarity":  {"type": "string", "enum": ["asserted", "possible", "forbidden"]},
                "evidence":  {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
        "constraint": {
            "type": "object",
            "required": ["id", "kind", "expression", "evidence"],
            "properties": {
                "id":         {"type": "string"},
                "kind":       {"type": "string", "enum": ["scope", "precondition", "filter", "requirement", "exception", "other"]},
                "expression": {"type": "object"},
                "evidence":   {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
        "taxonomy": {
            "type": "object",
            "required": ["id", "label", "taxonomy_type", "levels", "evidence"],
            "properties": {
                "id":            {"type": "string"},
                "label":         {"type": "string"},
                "taxonomy_type": {"type": "string", "enum": ["ordinal", "nominal", "boolean"]},
                "levels": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["id", "label", "order", "description"],
                        "properties": {
                            "id":          {"type": "string"},
                            "label":       {"type": "string"},
                            "order":       {"type": "integer"},
                            "description": {"type": "string"},
                            "prolog_atom": {"type": ["string", "null"]},
                        },
                        "additionalProperties": True,
                    },
                    "minItems": 1,
                },
                "evidence": {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
        "decision_rule": {
            "type": "object",
            "required": ["id", "label", "rules", "evidence"],
            "properties": {
                "id":    {"type": "string"},
                "label": {"type": "string"},
                "rules": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["if", "then"],
                        "properties": {"if": {"type": "object"}, "then": {"type": "object"}},
                        "additionalProperties": True,
                    },
                },
                "evidence": {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
        "question_frame": {
            "type": "object",
            "required": ["id", "question", "intent", "targets", "slots", "evidence"],
            "properties": {
                "id":       {"type": "string"},
                "question": {"type": "string"},
                "intent":   {"type": "string"},
                "targets":  {"type": "array", "items": {"type": "string"}},
                "slots": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["name", "slot_type", "required", "ask_if_missing"],
                        "properties": {
                            "name":           {"type": "string"},
                            "slot_type":      {"type": "string"},
                            "required":       {"type": "boolean"},
                            "ask_if_missing": {"type": "string"},
                        },
                        "additionalProperties": True,
                    },
                },
                "evidence": {"type": "array", "items": {"$ref": "#/$defs/evidence"}, "minItems": 1},
            },
            "additionalProperties": True,
        },
    },
    "additionalProperties": True,
}

_validator = Draft202012Validator(SCHEMA_CANONICAL) if Draft202012Validator else None


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_canonical(obj: Dict[str, Any]) -> List[str]:
    if _validator is None:
        return []
    errors = []
    for e in sorted(_validator.iter_errors(obj), key=lambda x: list(x.path)):
        errors.append(f"{list(e.path)}: {e.message}")
    return errors


# ---------------------------------------------------------------------------
# Text chunking
# ---------------------------------------------------------------------------
def chunk_text(text: str, max_chars: int = 6000, overlap: int = 300) -> List[str]:
    """Split text into chunks ~max_chars, with light overlap."""
    paras = [p.strip() for p in re.split(r"\n\s*\n+", text) if p.strip()]
    chunks: List[str] = []
    buf = ""
    for p in paras:
        if len(buf) + len(p) + 2 <= max_chars:
            buf = (buf + "\n\n" + p).strip()
        else:
            if buf:
                chunks.append(buf)
            if len(p) > max_chars:
                for i in range(0, len(p), max_chars - overlap):
                    chunks.append(p[i : i + max_chars])
                buf = ""
            else:
                buf = p
    if buf:
        chunks.append(buf)

    # add textual overlap
    if overlap > 0 and len(chunks) > 1:
        out = []
        prev_tail = ""
        for ch in chunks:
            merged = (prev_tail + "\n\n" + ch).strip() if prev_tail else ch
            out.append(merged)
            prev_tail = ch[-overlap:]
        chunks = out

    return chunks


# ---------------------------------------------------------------------------
# Extraction prompt
# ---------------------------------------------------------------------------
EXTRACTION_INSTRUCTIONS = """Você é um extrator semântico para o framework KnowOntoAsk.
Receberá um TEXTO LIVRE (em língua natural) e deve produzir APENAS um JSON estritamente válido,
conforme o schema canônico fornecido.

Regras:
1) NÃO invente informação: cada item extraído deve conter evidence.quote com um trecho que exista no texto.
2) Se o texto contiver definições, extraia em concepts.
3) Se contiver listas/níveis/escala/taxonomia (mesmo sem nome), extraia em taxonomies (taxonomy_type adequado).
4) Se contiver regras de decisão, matrizes ou condições -> extraia em decision_rules.
5) Se contiver perguntas (explícitas) ou requisitos em forma de pergunta -> extraia em question_frames.
6) relations devem usar predicate em snake_case e arguments com role/ref.
7) Se algum bloco não contiver um tipo, retorne a lista correspondente vazia (não remova chaves do JSON).

Formato de loc:
- use algo como "chunk:N" e, se possível, "chunk:N:excerpt".
""".strip()


def build_extraction_prompt(text_chunk: str, chunk_idx: int) -> str:
    schema_compact = json.dumps(SCHEMA_CANONICAL, ensure_ascii=False)
    return (
        f"INSTRUCTIONS:\n{EXTRACTION_INSTRUCTIONS}\n\n"
        f"SCHEMA_CANONICAL_JSON:\n{schema_compact}\n\n"
        f"TEXT (chunk:{chunk_idx}):\n\"\"\"\n{text_chunk}\n\"\"\"\n"
        f"\nOUTPUT: (return ONLY valid JSON)"
    )


# ---------------------------------------------------------------------------
# LLM JSON caller (robust)
# ---------------------------------------------------------------------------
def call_llm_json(
    prompt: str,
    model_name: str = "gemini-2.0-flash-lite",
    sleep_seconds: int = 20,
    max_tries: int = 6,
    model: object = None,
) -> Dict[str, Any]:
    """Call LLM and return parsed dict.  Robust to fences, BOM, control chars.

    Args:
        model: Any object with .generate_content(prompt) → response.text.
               When None, creates a Gemini model from model_name (legacy).
    """
    if model is None:
        if genai is None:
            raise RuntimeError(
                "google-generativeai not installed and no model object provided. "
                "Pass a model (e.g. OllamaModel) or install google-generativeai."
            )
        model = genai.GenerativeModel(model_name)

    def _strip_fences(s: str) -> str:
        s = s.strip()
        s = re.sub(r"^\s*```(?:json)?\s*", "", s, flags=re.IGNORECASE).strip()
        s = re.sub(r"\s*```\s*$", "", s).strip()
        return s

    def _remove_bad_controls(s: str) -> str:
        s = s.replace("\ufeff", "")
        s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
        return s

    last_err = None
    for attempt in range(1, max_tries + 1):
        try:
            resp = model.generate_content(
                prompt,
            )
            text = resp.text

            if isinstance(text, dict):
                return text
            if not isinstance(text, str):
                raise TypeError(f"LLM returned non-str: {type(text)}")

            t = _strip_fences(text)
            t = _remove_bad_controls(t)
            obj = json.loads(t, strict=False)
            return obj

        except Exception as e:
            last_err = e
            print(f"    ⚠️ attempt {attempt}/{max_tries} failed: {e}")
            time.sleep(sleep_seconds)

    raise RuntimeError(f"LLM failed after {max_tries} tries. Last error: {last_err}")


# Backward-compatible alias
call_gemini_json = call_llm_json


# ---------------------------------------------------------------------------
# Empty / merge helpers
# ---------------------------------------------------------------------------
_LIST_KEYS = [
    "concepts", "entities", "relations",
    "constraints", "taxonomies", "decision_rules", "question_frames",
]


def empty_canonical(language: str = "pt", source_id: str = "free_text") -> Dict[str, Any]:
    return {
        "doc_meta": {"language": language, "domain_hint": None, "source_id": source_id},
        **{k: [] for k in _LIST_KEYS},
    }


def merge_canonical(dst: Dict[str, Any], src: Dict[str, Any]) -> Dict[str, Any]:
    for k in _LIST_KEYS:
        dst[k].extend(src.get(k, []))
    return dst


# ---------------------------------------------------------------------------
# Normalisation (stable IDs, dedup)
# ---------------------------------------------------------------------------
def stable_id(prefix: str, s: str, n: int = 10) -> str:
    h = hashlib.sha1(s.encode("utf-8")).hexdigest()[:n]
    return f"{prefix}{h}"


def normalize_items_by_label(
    items: List[Dict[str, Any]], prefix: str, label_key: str
) -> List[Dict[str, Any]]:
    seen: Dict[str, Dict[str, Any]] = {}
    out: List[Dict[str, Any]] = []
    for it in items:
        label = (it.get(label_key) or "").strip()
        signature = label.lower()
        if not signature:
            ev = it.get("evidence", [{}])[0].get("quote", "")
            signature = ev.lower().strip()
        if not signature:
            signature = json.dumps(it, ensure_ascii=False)

        if signature in seen:
            tgt = seen[signature]
            if "aliases" in it and "aliases" in tgt:
                tgt["aliases"] = sorted(set(tgt["aliases"]) | set(it["aliases"]))
            tgt["evidence"] = tgt.get("evidence", []) + it.get("evidence", [])
            continue

        it2 = dict(it)
        it2["id"] = stable_id(prefix, signature)
        seen[signature] = it2
        out.append(it2)
    return out


def normalize_predicates(relations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for r in relations:
        r2 = dict(r)
        pred = (r2.get("predicate") or "").strip()
        pred = re.sub(r"[^a-zA-Z0-9_]+", "_", pred).lower()
        pred = re.sub(r"_+", "_", pred).strip("_")
        r2["predicate"] = pred or "related_to"
        out.append(r2)
    return out


def normalize_canonical(raw: Dict[str, Any]) -> Dict[str, Any]:
    n = dict(raw)
    n["concepts"]        = normalize_items_by_label(raw["concepts"],       "C_",  "label")
    n["entities"]        = normalize_items_by_label(raw["entities"],       "E_",  "label")
    n["taxonomies"]      = normalize_items_by_label(raw["taxonomies"],     "T_",  "label")
    n["question_frames"] = normalize_items_by_label(raw["question_frames"],"QF_", "question")
    n["relations"]       = normalize_predicates(raw["relations"])
    n["relations"]       = normalize_items_by_label(n["relations"],        "R_",  "predicate")
    n["constraints"]     = normalize_items_by_label(raw["constraints"],    "K_",  "kind")
    n["decision_rules"]  = normalize_items_by_label(raw["decision_rules"], "D_",  "label")
    return n


# ---------------------------------------------------------------------------
# YAML builder (koa-semreq format)
# ---------------------------------------------------------------------------
def build_koa_yaml(canon: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "schema_version": "koa-semreq-llm-0.3",
        "doc_meta": canon["doc_meta"],
        "concepts": [
            {
                "id": c["id"], "type": "concept",
                "label": c.get("label"), "definition": c.get("definition"),
                "aliases": c.get("aliases", []), "evidence": c.get("evidence", []),
            }
            for c in canon.get("concepts", [])
        ],
        "categories": [
            {
                "id": t["id"], "type": "category",
                "label": t.get("label"), "taxonomy_type": t.get("taxonomy_type"),
                "values": t.get("levels", []), "evidence": t.get("evidence", []),
            }
            for t in canon.get("taxonomies", [])
        ],
        "question_frames": [
            {
                "id": q["id"], "type": "question_frame",
                "question": q.get("question"), "intent": q.get("intent"),
                "targets": q.get("targets", []), "slots": q.get("slots", []),
                "evidence": q.get("evidence", []),
                "prolog_mapping": q.get("prolog_mapping"),
            }
            for q in canon.get("question_frames", [])
        ],
        "relations": canon.get("relations", []),
        "constraints": canon.get("constraints", []),
        "decision_rules": canon.get("decision_rules", []),
    }


# ---------------------------------------------------------------------------
# Prolog emitter
# ---------------------------------------------------------------------------
def _prolog_escape(s: str) -> str:
    s = s.replace("\\", "\\\\").replace('"', '\\"')
    s = s.replace("\n", "\\n")
    return f'"{s}"'


def emit_prolog(koa: Dict[str, Any]) -> str:
    lines: List[str] = []
    meta = koa.get("doc_meta", {})
    lines.append(f"% KOA Semantic Requirements (generated) - {datetime.datetime.utcnow().isoformat()}Z")
    lines.append(f"% source_id: {meta.get('source_id')}")
    lines.append("")

    # concepts
    for c in koa.get("concepts", []):
        cid = c["id"].lower()
        lines.append(f"concept({cid}).")
        if c.get("label"):
            lines.append(f"concept_label({cid}, {_prolog_escape(c['label'])}).")
        if c.get("definition"):
            lines.append(f"concept_definition({cid}, {_prolog_escape(c['definition'])}).")
        for a in c.get("aliases", []):
            lines.append(f"concept_alias({cid}, {_prolog_escape(a)}).")
        for ev in c.get("evidence", []):
            lines.append(f"evidence({cid}, {_prolog_escape(ev.get('quote', ''))}, {_prolog_escape(ev.get('loc', ''))}).")
        lines.append("")

    # categories / taxonomies
    for cat in koa.get("categories", []):
        tid = cat["id"].lower()
        lines.append(f"category({tid}).")
        if cat.get("label"):
            lines.append(f"category_label({tid}, {_prolog_escape(cat['label'])}).")
        tax_type = cat.get("taxonomy_type")
        if tax_type:
            lines.append(f"category_type({tid}, {tax_type}).")
        for lv in cat.get("values", []):
            lid = (lv.get("id") or stable_id("L_", json.dumps(lv, ensure_ascii=False))).lower()
            label = lv.get("label", "")
            order = int(lv.get("order", 0))
            desc = lv.get("description", "")
            lines.append(f"category_level({tid}, {lid}, {order}, {_prolog_escape(label)}, {_prolog_escape(desc)}).")
        for ev in cat.get("evidence", []):
            lines.append(f"evidence({tid}, {_prolog_escape(ev.get('quote', ''))}, {_prolog_escape(ev.get('loc', ''))}).")
        lines.append("")

    # question frames
    for q in koa.get("question_frames", []):
        qid = q["id"].lower()
        lines.append(f"question_frame({qid}).")
        if q.get("question"):
            lines.append(f"frame_question({qid}, {_prolog_escape(q['question'])}).")
        if q.get("intent"):
            lines.append(f"frame_intent({qid}, {_prolog_escape(q['intent'])}).")
        for t in q.get("targets", []):
            lines.append(f"frame_target({qid}, {_prolog_escape(t)}).")
        for s in q.get("slots", []):
            nm = (s.get("name") or "slot").lower()
            st = s.get("slot_type", "any")
            req = "true" if s.get("required") else "false"
            ask = s.get("ask_if_missing", "")
            lines.append(f"frame_slot({qid}, {_prolog_escape(nm)}, {_prolog_escape(st)}, {req}, {_prolog_escape(ask)}).")
        for ev in q.get("evidence", []):
            lines.append(f"evidence({qid}, {_prolog_escape(ev.get('quote', ''))}, {_prolog_escape(ev.get('loc', ''))}).")
        lines.append("")

    # relations
    for r in koa.get("relations", []):
        rid = r["id"].lower()
        pred = r.get("predicate", "related_to")
        pol = r.get("polarity", "possible")
        lines.append(f"relation({rid}, {_prolog_escape(pred)}, {_prolog_escape(pol)}).")
        for a in r.get("arguments", []):
            role = a.get("role", "arg")
            ref = a.get("ref", "")
            lines.append(f"relation_arg({rid}, {_prolog_escape(role)}, {_prolog_escape(ref)}).")
        for ev in r.get("evidence", []):
            lines.append(f"evidence({rid}, {_prolog_escape(ev.get('quote', ''))}, {_prolog_escape(ev.get('loc', ''))}).")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main orchestrator
# ---------------------------------------------------------------------------
def run_semantic_unpacking(
    input_text_path: str,
    output_dir: str,
    model_name: str = "gemini-2.0-flash-lite",
    language: str = "pt",
    domain: str = "contracts",
    model: object = None,
) -> Dict[str, str]:
    """
    Full semantic unpacking pipeline:
      1. Read free text
      2. Chunk
      3. Call Gemini per chunk → canonical JSON
      4. Validate + auto-fix
      5. Merge + normalise
      6. Export JSON, YAML, Prolog

    Returns dict with paths to generated files:
        {"json": ..., "yaml": ..., "prolog": ...}
    """
    input_path = Path(input_text_path)
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    source_id = input_path.name

    # 1. Read
    raw_text = input_path.read_text(encoding="utf-8")
    print(f"    📄 Input: {source_id} ({len(raw_text):,} chars)")

    # 2. Chunk
    chunks = chunk_text(raw_text)
    print(f"    📦 Chunks: {len(chunks)}")

    # 3-4. Extract + validate per chunk
    canonical_all = empty_canonical(language=language, source_id=source_id)

    for i, ch in enumerate(chunks):
        print(f"    🔄 Chunk {i + 1}/{len(chunks)} ...")
        prompt = build_extraction_prompt(ch, i)
        obj = call_llm_json(prompt, model_name=model_name, model=model)

        errs = validate_canonical(obj)
        if errs:
            print(f"      ⚠️ {len(errs)} validation errors — asking LLM to fix ...")
            fix_prompt = (
                prompt
                + "\n\nVALIDATION_ERRORS:\n"
                + "\n".join(errs[:30])
                + "\n\nCorrija o JSON para validar no schema. Não invente novos itens; preserve evidências."
            )
            obj = call_llm_json(fix_prompt, model_name=model_name, model=model)
            errs2 = validate_canonical(obj)
            if errs2:
                print(f"      ❌ Still {len(errs2)} errors after fix — accepting partial result")

        canonical_all = merge_canonical(canonical_all, obj)

    # 5. Normalise
    canonical_norm = normalize_canonical(canonical_all)
    errs_final = validate_canonical(canonical_norm)
    print(f"    📊 Normalised: {sum(len(canonical_norm[k]) for k in _LIST_KEYS)} items, {len(errs_final)} validation errors")

    # 6a. JSON
    json_path = out / "koa_semantic_requirements_extracted.json"
    json_path.write_text(
        json.dumps(canonical_norm, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"    💾 JSON: {json_path.name}")

    # 6b. YAML
    koa_yaml = build_koa_yaml(canonical_norm)
    yaml_path = out / "koa_semantic_requirements.yml"
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(koa_yaml, f, allow_unicode=True, sort_keys=False, width=120)
    print(f"    💾 YAML: {yaml_path.name}")

    # 6c. Prolog
    pl_text = emit_prolog(koa_yaml)
    pl_path = out / "koa_semantic_requirements.pl"
    pl_path.write_text(pl_text, encoding="utf-8")
    print(f"    💾 Prolog: {pl_path.name}")

    # Summary
    counts = {k: len(canonical_norm[k]) for k in _LIST_KEYS}
    print(f"    📊 Counts: {counts}")

    return {
        "json": str(json_path),
        "yaml": str(yaml_path),
        "prolog": str(pl_path),
        "canonical": canonical_norm,
        "koa_yaml": koa_yaml,
    }
