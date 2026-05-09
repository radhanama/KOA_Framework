from __future__ import annotations

from app.features.analyze_data_sources.service import AnalyzeDataSourcesService
from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_decision_list.schemas import (
    DecisionAlternativeArtifact,
    GenerateDecisionListJobResponse,
)
from app.features.generate_decision_logic.service import GenerateDecisionLogicService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.workflows.koa.service_helpers import normalize_text
from app.features.user_information_needs.service import UserInformationNeedsService


class GenerateDecisionListService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        generate_answers_service: GenerateAnswersService,
        generate_semantic_ground_service: GenerateSemanticGroundService,
        generate_decision_logic_service: GenerateDecisionLogicService,
        analyze_data_sources_service: AnalyzeDataSourcesService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.generate_answers_service = generate_answers_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.generate_decision_logic_service = generate_decision_logic_service
        self.analyze_data_sources_service = analyze_data_sources_service
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_list")

    def get_job(self, job_id: str) -> GenerateDecisionListJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDecisionListJobResponse.model_validate(data)
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateDecisionListJobResponse.model_validate(payload)

    def _collect_signal_state(self, *, answers, signal_aliases, link_by_criterion):
        signal_state: dict[str, dict] = {}
        for signal_name, aliases in signal_aliases.items():
            best_answer = None
            best_score = -1.0
            for answer in answers:
                lowered_question = normalize_text(answer.question)
                if not any(alias in lowered_question for alias in aliases):
                    continue
                score = self._answer_score(answer.answer_status)
                if score > best_score:
                    best_score = score
                    best_answer = answer
            link = link_by_criterion.get(best_answer.criterion_id) if best_answer else None
            contradictory = bool(link and link.contradictory_condition_ids)
            signal_state[signal_name] = {
                "score": max(0.0, best_score),
                "answer_id": best_answer.answer_id if best_answer else None,
                "criterion_id": best_answer.criterion_id if best_answer else None,
                "link_id": link.link_id if link else None,
                "gap_ids": list(link.gap_ids) if link else [],
                "contradictory": contradictory,
            }
        return signal_state

    def _answer_score(self, answer_status: str) -> float:
        if answer_status == "supported":
            return 1.0
        if answer_status == "partial":
            return 0.6
        return 0.0

    def _required_major_factor_count(self, policy_snapshot) -> int:
        option = "two_major_factors"
        if policy_snapshot is not None:
            item = self.domain_policy_service.get_item(policy_snapshot, "criticality_high_threshold")
            if item is not None:
                option = item.selected_option
        mapping = {
            "one_major_factor": 1,
            "two_major_factors": 2,
            "three_or_more_factors": 3,
            "must_include_critical_process": 2,
        }
        return mapping.get(option, 2)

    def _resolve_recommended_level(self, signal_state: dict[str, dict], threshold: int) -> str:
        critical_trigger = max(
            signal_state["hosts_data_or_systems"]["score"],
            signal_state["identity_network_security"]["score"],
        )
        major_scores = [
            signal_state["sensitive_information"]["score"],
            signal_state["privileged_access"]["score"],
            signal_state["critical_process"]["score"],
        ]
        major_supported = sum(1 for score in major_scores if score >= 0.75)
        major_partial = sum(1 for score in major_scores if 0.35 <= score < 0.75)
        low_signal = signal_state["only_admin_support"]["score"]
        total_gaps = sum(len(signal["gap_ids"]) for signal in signal_state.values())

        if critical_trigger >= 0.75:
            return "critical"
        if major_supported >= threshold or (major_supported + major_partial) >= max(threshold, 2):
            return "high"
        if major_supported >= 1 or major_partial >= 1:
            return "medium"
        if low_signal >= 0.75 and critical_trigger < 0.35 and major_supported == 0:
            return "low"
        if total_gaps > 0:
            return "insufficient"
        return "low"

    def _build_decision_item(
        self,
        *,
        decision_level: str,
        decision_label: str,
        support_score: float,
        signal_state: dict[str, dict],
        open_gap_ids: list[str],
    ) -> DecisionAlternativeArtifact:
        supporting_signals = [
            name
            for name, state in signal_state.items()
            if state["score"] >= 0.6
        ]
        missing_signals = [
            name
            for name, state in signal_state.items()
            if state["score"] <= 0.0
        ]
        contradictory_signals = [
            name
            for name, state in signal_state.items()
            if state["contradictory"]
        ]
        supporting_answer_ids = [
            state["answer_id"]
            for state in signal_state.values()
            if state["answer_id"] and state["score"] >= 0.6
        ]
        supporting_criterion_ids = [
            state["criterion_id"]
            for state in signal_state.values()
            if state["criterion_id"] and state["score"] >= 0.6
        ]
        supporting_link_ids = [
            state["link_id"]
            for state in signal_state.values()
            if state["link_id"] and state["score"] >= 0.6
        ]
        return DecisionAlternativeArtifact(
            decision_item_id=f"decision_{decision_level}",
            decision_label=decision_label,
            decision_level=decision_level,
            rank=0,
            support_score=round(max(0.0, min(1.0, support_score)), 2),
            decision_status="alternative",
            summary=self._build_item_summary(decision_label, support_score, supporting_signals, open_gap_ids),
            supporting_answer_ids=supporting_answer_ids,
            supporting_criterion_ids=supporting_criterion_ids,
            supporting_link_ids=supporting_link_ids,
            supporting_signals=supporting_signals,
            missing_signals=missing_signals,
            contradictory_signals=contradictory_signals,
            open_gap_ids=open_gap_ids,
        )

    def _build_item_summary(
        self,
        decision_label: str,
        support_score: float,
        supporting_signals: list[str],
        open_gap_ids: list[str],
    ) -> str:
        signal_text = ", ".join(supporting_signals[:4]) if supporting_signals else "nenhum sinal forte"
        return (
            f"{decision_label} recebeu score {round(support_score, 2)} com base em {signal_text}; "
            f"gaps formais em aberto: {len(open_gap_ids)}."
        )

    def _score_critical(self, signal_state: dict[str, dict]) -> float:
        return (
            max(
                signal_state["hosts_data_or_systems"]["score"],
                signal_state["identity_network_security"]["score"],
            )
            + 0.12 * sum(
                1
                for name in ("sensitive_information", "privileged_access", "critical_process")
                if signal_state[name]["score"] >= 0.75
            )
        )

    def _score_high(self, signal_state: dict[str, dict], threshold: int) -> float:
        major_scores = [
            signal_state["sensitive_information"]["score"],
            signal_state["privileged_access"]["score"],
            signal_state["critical_process"]["score"],
        ]
        major_supported = sum(1 for score in major_scores if score >= 0.75)
        major_partial = sum(1 for score in major_scores if 0.35 <= score < 0.75)
        base = 0.25 * major_supported + 0.12 * major_partial
        if major_supported >= threshold:
            base += 0.25
        return base

    def _score_medium(self, signal_state: dict[str, dict]) -> float:
        major_scores = [
            signal_state["sensitive_information"]["score"],
            signal_state["privileged_access"]["score"],
            signal_state["critical_process"]["score"],
        ]
        return 0.2 + 0.12 * sum(major_scores) + 0.05 * signal_state["audit_rights"]["score"]

    def _score_low(self, signal_state: dict[str, dict]) -> float:
        major_supported = sum(
            1
            for name in ("sensitive_information", "privileged_access", "critical_process")
            if signal_state[name]["score"] >= 0.75
        )
        return (
            0.55 * signal_state["only_admin_support"]["score"]
            + (0.2 if major_supported == 0 else 0.0)
            - 0.1 * major_supported
        )

    def _score_insufficient(self, signal_state: dict[str, dict], open_gap_count: int) -> float:
        no_strong_signal = all(state["score"] < 0.6 for state in signal_state.values())
        return 0.45 + (0.08 * open_gap_count) + (0.15 if no_strong_signal else 0.0)
