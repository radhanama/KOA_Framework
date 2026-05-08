from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_user_intent.service import ExtractUserIntentService
from app.features.generate_decision_consistency.schemas import (
    DecisionItemConsistencyArtifact,
    GenerateDecisionConsistencyJobResponse,
    GenerateDecisionConsistencyRequest,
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

    def start_job(
        self,
        payload: GenerateDecisionConsistencyRequest,
    ) -> GenerateDecisionConsistencyJobResponse:
        user_intent_job = self.extract_user_intent_service.get_job(payload.user_intent_job_id)
        if user_intent_job is None:
            raise ValueError(f"User intent job '{payload.user_intent_job_id}' was not found.")
        decision_list_job = self.generate_decision_list_service.get_job(payload.decision_list_job_id)
        if decision_list_job is None:
            raise ValueError(f"Decision list job '{payload.decision_list_job_id}' was not found.")
        explanations_job = self.generate_decision_explanations_service.get_job(
            payload.decision_explanations_job_id
        )
        if explanations_job is None:
            raise ValueError(
                f"Decision explanations job '{payload.decision_explanations_job_id}' was not found."
            )
        semantic_ground_job = self.generate_semantic_ground_service.get_job(
            payload.semantic_ground_job_id
        )
        if semantic_ground_job is None:
            raise ValueError(
                f"Semantic ground job '{payload.semantic_ground_job_id}' was not found."
            )

        explanation_by_item = {
            explanation.decision_item_id: explanation for explanation in explanations_job.explanations
        }
        consistency_items: list[DecisionItemConsistencyArtifact] = []
        for item in decision_list_job.decision_list:
            explanation = explanation_by_item.get(item.decision_item_id)
            checks_passed: list[str] = []
            checks_failed: list[str] = []
            if item.supporting_answer_ids:
                checks_passed.append("supporting_answers_present")
            else:
                checks_failed.append("supporting_answers_missing")
            if item.supporting_link_ids:
                checks_passed.append("formal_links_present")
            else:
                checks_failed.append("formal_links_missing")
            if explanation is not None:
                checks_passed.append("item_explanation_present")
            else:
                checks_failed.append("item_explanation_missing")
            if item.contradictory_signals:
                checks_failed.append("contradictory_signals_present")
            else:
                checks_passed.append("no_contradictory_signals")
            if item.open_gap_ids:
                checks_failed.append("open_gaps_present")
            else:
                checks_passed.append("no_open_gaps")

            score = item.support_score
            score += 0.08 if explanation is not None else -0.08
            score += 0.08 if item.supporting_answer_ids else -0.18
            score += 0.05 if item.supporting_link_ids else -0.05
            score -= 0.12 * len(item.contradictory_signals)
            score -= 0.04 * len(item.open_gap_ids)
            score = round(max(0.0, min(1.0, score)), 2)

            if item.contradictory_signals and score < 0.5:
                verdict = "inconsistent"
            elif item.open_gap_ids and score < 0.75:
                verdict = "open_with_gaps"
            elif score >= 0.75:
                verdict = "consistent"
            else:
                verdict = "partially_consistent"

            consistency_items.append(
                DecisionItemConsistencyArtifact(
                    decision_item_id=item.decision_item_id,
                    decision_label=item.decision_label,
                    consistency_score=score,
                    consistency_verdict=verdict,
                    checks_passed=checks_passed,
                    checks_failed=checks_failed,
                    unresolved_gap_ids=item.open_gap_ids,
                    contradictory_criterion_ids=item.supporting_criterion_ids
                    if item.contradictory_signals
                    else [],
                    explanation_present=explanation is not None,
                )
            )

        recommended_item = next(
            (item for item in decision_list_job.decision_list if item.decision_status in {"recommended", "insufficient"}),
            decision_list_job.decision_list[0] if decision_list_job.decision_list else None,
        )
        recommended_consistency = next(
            (
                item
                for item in consistency_items
                if recommended_item is not None and item.decision_item_id == recommended_item.decision_item_id
            ),
            consistency_items[0] if consistency_items else None,
        )
        if recommended_consistency is None:
            overall_status = "inconsistent"
        elif recommended_consistency.consistency_verdict == "consistent":
            overall_status = (
                "partially_consistent"
                if any(item.consistency_verdict == "inconsistent" for item in consistency_items)
                else "consistent"
            )
        elif recommended_consistency.consistency_verdict == "open_with_gaps":
            overall_status = "open_with_gaps"
        elif recommended_consistency.consistency_verdict == "inconsistent":
            overall_status = "inconsistent"
        else:
            overall_status = "partially_consistent"

        koa_result_summary = self._build_summary(
            recommended_item=recommended_item,
            recommended_consistency=recommended_consistency,
            semantic_ground_job=semantic_ground_job,
        )
        notes = [
            "Este artefato cobre os Passos 9 e 10 do KOA: consistency check e retorno final combinado.",
            "O consistency_status final e calculado por item e consolidado para a alternativa recomendada.",
            "O retorno KOA consolidado agora inclui user_intent, decision_list, item_explanations e consistency_status no mesmo pacote.",
        ]

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        decision_consistency_path = job_dir / "decision_consistency.json"
        koa_result_path = job_dir / "koa_result.json"
        koa_result_payload = {
            "job_id": job_id,
            "user_intent": user_intent_job.user_intent.model_dump(mode="json"),
            "decision_list": [item.model_dump(mode="json") for item in decision_list_job.decision_list],
            "item_explanations": [
                item.model_dump(mode="json") for item in explanations_job.explanations
            ],
            "consistency_status": overall_status,
            "recommended_decision_item_id": recommended_item.decision_item_id if recommended_item else None,
            "koa_result_summary": koa_result_summary,
        }
        write_json(koa_result_path, koa_result_payload)
        write_json(
            decision_consistency_path,
            {
                "job_id": job_id,
                "user_intent_job_id": payload.user_intent_job_id,
                "decision_list_job_id": payload.decision_list_job_id,
                "decision_explanations_job_id": payload.decision_explanations_job_id,
                "semantic_ground_job_id": payload.semantic_ground_job_id,
                "koa_result_path": str(koa_result_path),
                "user_intent": user_intent_job.user_intent.model_dump(mode="json"),
                "consistency_status": overall_status,
                "recommended_decision_item_id": recommended_item.decision_item_id if recommended_item else None,
                "decision_list": [item.model_dump(mode="json") for item in decision_list_job.decision_list],
                "item_explanations": [
                    item.model_dump(mode="json") for item in explanations_job.explanations
                ],
                "item_consistency": [item.model_dump(mode="json") for item in consistency_items],
                "koa_result_summary": koa_result_summary,
                "notes": notes,
            },
        )

        response = GenerateDecisionConsistencyJobResponse(
            job_id=job_id,
            status="completed",
            user_intent_job_id=payload.user_intent_job_id,
            decision_list_job_id=payload.decision_list_job_id,
            decision_explanations_job_id=payload.decision_explanations_job_id,
            semantic_ground_job_id=payload.semantic_ground_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            decision_consistency_path=str(decision_consistency_path),
            koa_result_path=str(koa_result_path),
            consistency_status=overall_status,
            recommended_decision_item_id=recommended_item.decision_item_id if recommended_item else None,
            user_intent=user_intent_job.user_intent,
            decision_list=decision_list_job.decision_list,
            item_explanations=explanations_job.explanations,
            item_consistency=consistency_items,
            koa_result_summary=koa_result_summary,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateDecisionConsistencyJobResponse | None:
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
