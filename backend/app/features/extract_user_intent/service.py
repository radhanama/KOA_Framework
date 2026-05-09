from __future__ import annotations

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_user_intent.schemas import GenerateUserIntentJobResponse
from app.workflows.koa.service_helpers import normalize_text
from app.features.user_information_needs.service import UserInformationNeedsService


class ExtractUserIntentService:
    def __init__(self, user_information_needs_service: UserInformationNeedsService) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_user_intent")

    def get_job(self, job_id: str) -> GenerateUserIntentJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateUserIntentJobResponse.model_validate(data)
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateUserIntentJobResponse.model_validate(payload)

    def _classify_information_kind(self, item: str) -> str:
        lowered = normalize_text(item)
        if any(token in lowered for token in ("deve", "must", "precisa", "should")):
            return "constraint"
        if any(token in lowered for token in ("classific", "critica", "criticidade", "matriz", "avali")):
            return "goal"
        if any(token in lowered for token in ("politica", "policy", "threshold")):
            return "policy_hint"
        return "context"

    def _build_summary(
        self,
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

    def _extract_policy_items(self, raw_value: str | None) -> list[str]:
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
