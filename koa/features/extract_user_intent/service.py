"""Static helpers for the extract_user_intent feature.

No state, no class. The job calls these functions directly. Anything stateful
(persistent storage) is reached through static factories.
"""
from __future__ import annotations

from datetime import datetime, timezone

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.extract_user_intent.schemas import GenerateUserIntentJobResponse
from koa.features.extract_user_intent.schemas import UserIntentArtifact
from koa.workflows.koa.service_helpers import normalize_text


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "extract_user_intent")


def get_job(job_id: str) -> GenerateUserIntentJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateUserIntentJobResponse.model_validate(data)
    for filename in ("user_intent.json", "job.json"):
        job_file = JOBS_DIR / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return GenerateUserIntentJobResponse.model_validate(payload)
        except Exception:
            artifact = UserIntentArtifact.model_validate(payload["user_intent"])
            return GenerateUserIntentJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                session_id=payload["session_id"],
                source_id=payload.get("source_id"),
                base_ontology_id=payload.get("base_ontology_id"),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                user_intent_path=str(job_file),
                information_count=len(artifact.user_informations),
                question_count=len(artifact.explicit_questions),
                focus_count=len(artifact.focus_concept_ids),
                user_intent=artifact,
                notes=payload.get("notes", []),
            )
    return None


def classify_information_kind(item: str) -> str:
    lowered = normalize_text(item)
    if any(token in lowered for token in ("deve", "must", "precisa", "should")):
        return "constraint"
    if any(token in lowered for token in ("classific", "critica", "criticidade", "matriz", "avali")):
        return "goal"
    if any(token in lowered for token in ("politica", "policy", "threshold")):
        return "policy_hint"
    return "context"


def build_summary(
    *,
    case_name: str | None,
    decision_dimensions: list[str],
    explicit_questions: list[str],
) -> str:
    dimensions_text = ", ".join(decision_dimensions[:4]) if decision_dimensions else "case assessment"
    question_count = len(explicit_questions)
    case_label = case_name or "Caso atual"
    return (
        f"{case_label}: o intent principal e construir uma decisao rastreavel sobre "
        f"{dimensions_text.lower()}, preservando {question_count} pergunta(s) explicita(s) do usuario "
        "e qualquer politica decisoria fornecida para esta rodada."
    )


def extract_policy_items(raw_value: str | None) -> list[str]:
    if not raw_value:
        return []
    items: list[str] = []
    seen: set[str] = set()
    for raw_line in raw_value.splitlines():
        for fragment in raw_line.split(";"):
            candidate = fragment.strip(" -:\t")
            if not candidate:
                continue
            normalized = normalize_text(candidate)
            if normalized in seen:
                continue
            seen.add(normalized)
            items.append(candidate)
    return items
