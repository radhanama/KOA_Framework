from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class Box:
    """Data container passed between pipeline jobs.

    Standard fields are typed so that typos are caught by static analysis.
    Jobs may still set extra attributes for backward-compat, but prefer
    using ``artifacts`` for truly dynamic data.

    Standard path fields:
        input_dir              — input directory with source files
        output_dir             — output directory for generated files
        ufo_ontology_file      — path to UFO ontology base
        ontology_bootstrap_file— bootstrap ontology file path
        semantic_requirements_file — semantic requirements YAML path
        semantic_bridge_file   — semantic bridge file path
        competency_questions_file  — competency questions text file path

    Runtime / LLM fields (previously dynamic attributes):
        llm_model              — pre-configured LLM object (.generate_content)
        llm_model_name         — model name string (e.g. 'qwen2.5:3b')
        gemini_model           — legacy Gemini model name string
        language               — language code (e.g. 'pt', 'en')
        domain                 — domain hint (e.g. 'academic_cs')

    Flexible storage:
        artifacts              — dict for any inter-stage data
    """
    # ── Path fields ──────────────────────────────────────────────────────
    input_dir: Optional[str] = None
    output_dir: Optional[str] = None
    ufo_ontology_file: Optional[str] = None

    # Generated file paths (set by jobs during execution)
    ontology_bootstrap_file: Optional[str] = None
    semantic_requirements_file: Optional[str] = None
    semantic_bridge_file: Optional[str] = None
    competency_questions_file: Optional[str] = None

    # ── Runtime / LLM fields ────────────────────────────────────────────
    llm_model: Optional[Any] = None
    llm_model_name: Optional[str] = None
    gemini_model: Optional[str] = None
    language: str = "pt"
    domain: str = ""

    # ── Flexible storage ─────────────────────────────────────────────────
    artifacts: Dict[str, Any] = field(default_factory=dict)
