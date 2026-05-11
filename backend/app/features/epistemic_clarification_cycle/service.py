"""Static helpers for the epistemic_clarification_cycle feature."""
from __future__ import annotations

import json
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.epistemic_clarification_cycle.schemas import (
    ClarificationCycleJobResponse,
    ClarificationPrompt,
)


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "epistemic_clarification_cycle")


def get_job(job_id: str) -> ClarificationCycleJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return ClarificationCycleJobResponse.model_validate(data)
    for filename in ("clarification_cycle.json", "job.json"):
        job_file = JOBS_DIR / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return ClarificationCycleJobResponse.model_validate(payload)
        except Exception:
            from datetime import datetime, timezone
            return ClarificationCycleJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                session_id=payload.get("session_id", ""),
                semantic_requirements_job_id=payload.get("semantic_requirements_job_id", ""),
                semantic_ground_job_id=payload.get("semantic_ground_job_id", ""),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                clarification_cycle_path=str(job_file),
                prompt_count=len(payload.get("prompts", [])),
                resolved_prompt_count=sum(1 for p in payload.get("prompts", []) if p.get("status") == "resolved"),
                prompts=payload.get("prompts", []),
                notes=payload.get("notes", []),
            )
    return None


def to_prompt(
    ambiguity: dict,
    *,
    source_stage: str,
    commitments_by_question: dict[str, object],
    allow_user_clarifications: bool,
) -> ClarificationPrompt:
    question = str(ambiguity.get("question", "")).strip()
    commitment = commitments_by_question.get(question)
    return ClarificationPrompt(
        prompt_id=str(ambiguity.get("ambiguity_id", uuid4())),
        category=str(ambiguity.get("category", "semantic_ambiguity")),
        question=question,
        why_ambiguous=str(ambiguity.get("why_ambiguous", "")).strip(),
        options=[str(item).strip() for item in ambiguity.get("options", []) if str(item).strip()],
        recommended_option=str(ambiguity.get("recommended_option", "")).strip() or None,
        source_stage=source_stage,
        policy_key=str(ambiguity.get("policy_key", "")).strip() or None,
        formal_rule=str(ambiguity.get("formal_rule", "")).strip() or None,
        affected_stages=[str(item).strip() for item in ambiguity.get("affected_stages", []) if str(item).strip()],
        expected_after_state=str(ambiguity.get("expected_after_state", "")).strip() or None,
        status=(
            "resolved"
            if commitment is not None
            else "open"
            if allow_user_clarifications
            else "suppressed"
        ),
        resolved_by_commitment_id=getattr(commitment, "commitment_id", None),
        resolution_source="human_commitment" if commitment is not None else None,
        resolution_summary=(
            None
            if allow_user_clarifications or commitment is not None
            else "Prompt suppressed because the session is configured not to ask the user for clarification."
        ),
    )


def attempt_llm_resolution(*, session, gap, resolution) -> dict | None:
    from app.factories import get_answer_enhancer_service

    if not session.has_api_key or not gap.suggested_options:
        return None
    if gap.policy_key == "conflict_resolution_priority":
        return None
    prompt = json.dumps(
        {
            "instruction": (
                "You are resolving a semantic clarification gap for a contract-analysis framework. "
                "Choose one option only if the recommendation is strongly supported by the gap description "
                "and expected outcome. Do not choose options that mean asking the human user; leave those "
                "unresolved by returning a confidence below 0.8. Return strict JSON with keys "
                "selected_option, confidence, rationale. Write the rationale in Portuguese."
            ),
            "gap": {
                "gap_id": gap.gap_id,
                "gap_type": gap.gap_type,
                "description": gap.description,
                "why_it_blocks_closure": gap.why_it_blocks_closure,
                "question": gap.suggested_question,
                "options": list(gap.suggested_options),
                "recommended_option": gap.recommended_option,
                "expected_after_state": gap.expected_after_state,
                "formal_rule": resolution.formal_rule if resolution else None,
            },
        },
        ensure_ascii=False,
    )
    try:
        raw_payload, _model = get_answer_enhancer_service().generate_json(
            provider=session.provider,
            api_key=session.api_key,
            preferred_model=session.llm_model,
            prompt=prompt,
        )
        parsed = safe_parse_json(raw_payload)
        selected_option = str(parsed.get("selected_option", "")).strip()
        confidence = float(parsed.get("confidence", 0.0) or 0.0)
        rationale = str(parsed.get("rationale", "")).strip()
        if requires_human_confirmation(selected_option):
            return None
        if selected_option not in gap.suggested_options or confidence < 0.8:
            return None
        return {
            "selected_option": selected_option,
            "confidence": confidence,
            "rationale": rationale or "Resolvido automaticamente pela LLM porque a opção estava fortemente apoiada pelo contexto da lacuna.",
        }
    except Exception:
        return None


def attempt_llm_ambiguity_resolution(*, session, ambiguity: dict) -> dict | None:
    from app.factories import get_answer_enhancer_service

    options = [str(item).strip() for item in ambiguity.get("options", []) if str(item).strip()]
    if not session.has_api_key or not options:
        return None
    prompt = json.dumps(
        {
            "instruction": (
                "Voce esta resolvendo uma ambiguidade semantica em um framework de analise contratual. "
                "Escolha uma opcao apenas se ela estiver fortemente apoiada pela descricao da ambiguidade "
                "e pelo contexto do caso. Se a opcao significar perguntar ao humano, ou se faltar contexto, "
                "retorne confidence abaixo de 0.8. Retorne JSON estrito com selected_option, confidence e rationale. "
                "Escreva a justificativa em portugues."
            ),
            "ambiguity": {
                "ambiguity_id": ambiguity.get("ambiguity_id"),
                "category": ambiguity.get("category"),
                "question": ambiguity.get("question"),
                "why_ambiguous": ambiguity.get("why_ambiguous"),
                "options": options,
                "recommended_option": ambiguity.get("recommended_option"),
            },
        },
        ensure_ascii=False,
    )
    try:
        raw_payload, _model = get_answer_enhancer_service().generate_json(
            provider=session.provider,
            api_key=session.api_key,
            preferred_model=session.llm_model,
            prompt=prompt,
        )
        parsed = safe_parse_json(raw_payload)
        selected_option = str(parsed.get("selected_option", "")).strip()
        confidence = float(parsed.get("confidence", 0.0) or 0.0)
        rationale = str(parsed.get("rationale", "")).strip()
        if requires_human_confirmation(selected_option):
            return None
        if selected_option not in options or confidence < 0.8:
            return None
        return {
            "selected_option": selected_option,
            "confidence": confidence,
            "rationale": rationale or "Resolvido automaticamente pela LLM com alta confianca.",
        }
    except Exception:
        return None


def requires_human_confirmation(selected_option: str) -> bool:
    normalized = selected_option.strip().lower()
    return any(
        marker in normalized
        for marker in (
            "request_human",
            "human_confirmation",
            "ask_user",
            "review_required",
            "confirmacao_humana",
            "perguntar_ao_usuario",
            "perguntar ao usuario",
            "perguntar ao humano",
        )
    )


def safe_parse_json(raw_payload: str) -> dict:
    normalized = raw_payload.strip()
    if normalized.startswith("```"):
        normalized = normalized.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(normalized)
