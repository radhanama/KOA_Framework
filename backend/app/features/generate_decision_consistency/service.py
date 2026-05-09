"""Static helpers for the generate_decision_consistency feature."""
from __future__ import annotations

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_decision_consistency.schemas import (
    GenerateDecisionConsistencyJobResponse,
)


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "generate_decision_consistency")


def get_job(job_id: str) -> GenerateDecisionConsistencyJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateDecisionConsistencyJobResponse.model_validate(data)
    payload = read_json(JOBS_DIR / job_id / "job.json", default=None)
    if payload is None:
        return None
    return GenerateDecisionConsistencyJobResponse.model_validate(payload)


def build_summary(*, recommended_item, recommended_consistency, semantic_ground_job) -> str:
    if recommended_item is None or recommended_consistency is None:
        return "Nenhuma alternativa decisoria foi produzida."
    return (
        f"A alternativa recomendada foi '{recommended_item.decision_label}' "
        f"com consistency_status '{recommended_consistency.consistency_verdict}' "
        f"e {len(semantic_ground_job.gaps)} gap(s) formal(is) no semantic ground."
    )
