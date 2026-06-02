"""Static helpers for the generate_decision_consistency feature."""
from __future__ import annotations

from datetime import datetime, timezone

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.generate_decision_consistency.schemas import (
    GenerateDecisionConsistencyJobResponse,
)


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "generate_decision_consistency")


def get_job(job_id: str) -> GenerateDecisionConsistencyJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateDecisionConsistencyJobResponse.model_validate(data)
    for filename in ("decision_consistency.json", "koa_result.json", "job.json"):
        job_file = JOBS_DIR / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return GenerateDecisionConsistencyJobResponse.model_validate(payload)
        except Exception:
            return GenerateDecisionConsistencyJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                user_intent_job_id=payload.get("user_intent_job_id", ""),
                decision_list_job_id=payload.get("decision_list_job_id", ""),
                decision_explanations_job_id=payload.get("decision_explanations_job_id", ""),
                semantic_ground_job_id=payload.get("semantic_ground_job_id", ""),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                decision_consistency_path=str(job_file.parent / "decision_consistency.json"),
                koa_result_path=str(job_file.parent / "koa_result.json"),
                consistency_status=payload.get("consistency_status", "open_with_gaps"),
                recommended_decision_item_id=payload.get("recommended_decision_item_id"),
                user_intent=payload.get("user_intent", {}),
                decision_list=payload.get("decision_list", []),
                item_explanations=payload.get("item_explanations", []),
                item_consistency=payload.get("item_consistency", []),
                koa_result_summary=payload.get("koa_result_summary", ""),
                notes=payload.get("notes", []),
            )
    return None


def build_summary(*, recommended_item, recommended_consistency, semantic_ground_job) -> str:
    if recommended_item is None or recommended_consistency is None:
        return "Nenhuma alternativa decisoria foi produzida."
    return (
        f"A alternativa recomendada foi '{recommended_item.decision_label}' "
        f"com consistency_status '{recommended_consistency.consistency_verdict}' "
        f"e {len(semantic_ground_job.gaps)} gap(s) formal(is) no semantic ground."
    )
