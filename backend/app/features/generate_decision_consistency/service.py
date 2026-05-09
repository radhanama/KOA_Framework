from __future__ import annotations

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_user_intent.service import ExtractUserIntentService
from app.features.generate_decision_consistency.schemas import (
    GenerateDecisionConsistencyJobResponse,
)
from app.features.generate_decision_explanations.service import GenerateDecisionExplanationsService
from app.features.generate_decision_list.service import GenerateDecisionListService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService


class GenerateDecisionConsistencyService:
    def __init__(
        self,
        extract_user_intent_service: ExtractUserIntentService,
        generate_decision_list_service: GenerateDecisionListService,
        generate_decision_explanations_service: GenerateDecisionExplanationsService,
        generate_semantic_ground_service: GenerateSemanticGroundService,
    ) -> None:
        self.extract_user_intent_service = extract_user_intent_service
        self.generate_decision_list_service = generate_decision_list_service
        self.generate_decision_explanations_service = generate_decision_explanations_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_consistency")

    def get_job(self, job_id: str) -> GenerateDecisionConsistencyJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDecisionConsistencyJobResponse.model_validate(data)
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateDecisionConsistencyJobResponse.model_validate(payload)

    def _build_summary(self, *, recommended_item, recommended_consistency, semantic_ground_job) -> str:
        if recommended_item is None or recommended_consistency is None:
            return "Nenhuma alternativa decisoria foi produzida."
        return (
            f"A alternativa recomendada foi '{recommended_item.decision_label}' "
            f"com consistency_status '{recommended_consistency.consistency_verdict}' "
            f"e {len(semantic_ground_job.gaps)} gap(s) formal(is) no semantic ground."
        )
