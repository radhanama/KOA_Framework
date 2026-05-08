from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.features.analyze_data_sources.service import AnalyzeDataSourcesService
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_decision_list.schemas import (
    DecisionAlternativeArtifact,
    GenerateDecisionListJobResponse,
    GenerateDecisionListRequest,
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

    def start_job(
        self,
        payload: GenerateDecisionListRequest,
    ) -> GenerateDecisionListJobResponse:
        session = self.user_information_needs_service.get_internal_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")
        answers_job = self.generate_answers_service.get_job(payload.answers_job_id)
        if answers_job is None:
            raise ValueError(f"Answers job '{payload.answers_job_id}' was not found.")
        semantic_ground_job = self.generate_semantic_ground_service.get_job(
            payload.semantic_ground_job_id
        )
        if semantic_ground_job is None:
            raise ValueError(
                f"Semantic ground job '{payload.semantic_ground_job_id}' was not found."
            )
        decision_logic_job = self.generate_decision_logic_service.get_job(
            payload.decision_logic_job_id
        )
        if decision_logic_job is None:
            raise ValueError(
                f"Decision logic job '{payload.decision_logic_job_id}' was not found."
            )
        data_source_job = self.analyze_data_sources_service.get_job(payload.data_source_analysis_job_id)
        if data_source_job is None:
            raise ValueError(
                f"Data source analysis job '{payload.data_source_analysis_job_id}' was not found."
            )

        link_by_criterion = {
            link.criterion_id: link for link in semantic_ground_job.links
        }
        signal_aliases = {
            "hosts_data_or_systems": (
                "hospeda dados",
                "hospeda dados ou sistemas",
                "hosts data or systems",
            ),
            "identity_network_security": (
                "opera identidade",
                "opera identidade redes seguranca",
                "identity",
                "redes",
                "networks",
                "seguranca",
                "security",
            ),
            "sensitive_information": (
                "informacao sensivel",
                "informacoes sensiveis",
                "dados pessoais",
                "sigilosas",
                "sensitive information",
                "personal data",
            ),
            "privileged_access": (
                "acesso administrativo",
                "acesso privilegiado",
                "administrative access",
                "privileged access",
            ),
            "critical_process": (
                "processo critico",
                "sistema principal",
                "servico essencial",
                "critical process",
                "core system",
                "essential service",
            ),
            "only_admin_support": (
                "apenas suporte administrativo",
                "only administrative support",
            ),
            "subcontracting": (
                "subcontratar",
                "subcontratacao",
                "subcontracting",
            ),
            "audit_rights": (
                "auditoria",
                "fiscalizacao",
                "audit",
                "inspection",
            ),
        }
        signal_state = self._collect_signal_state(
            answers=answers_job.answers,
            signal_aliases=signal_aliases,
            link_by_criterion=link_by_criterion,
        )
        threshold = self._required_major_factor_count(semantic_ground_job.policy_snapshot)
        recommended_level = self._resolve_recommended_level(signal_state, threshold)
        open_gap_ids = sorted({gap.gap_id for gap in semantic_ground_job.gaps})

        decision_items = [
            self._build_decision_item(
                decision_level="critical",
                decision_label="Criticidade critica",
                support_score=self._score_critical(signal_state),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            self._build_decision_item(
                decision_level="high",
                decision_label="Criticidade alta",
                support_score=self._score_high(signal_state, threshold),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            self._build_decision_item(
                decision_level="medium",
                decision_label="Criticidade media",
                support_score=self._score_medium(signal_state),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            self._build_decision_item(
                decision_level="low",
                decision_label="Criticidade baixa",
                support_score=self._score_low(signal_state),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            self._build_decision_item(
                decision_level="insufficient",
                decision_label="Evidencia insuficiente para classificar",
                support_score=self._score_insufficient(signal_state, len(open_gap_ids)),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
        ]
        decision_items.sort(key=lambda item: item.support_score, reverse=True)
        ordered_items: list[DecisionAlternativeArtifact] = []
        for index, item in enumerate(decision_items, start=1):
            status = (
                "recommended"
                if item.decision_level == recommended_level
                else "alternative"
                if item.support_score >= 0.35
                else "rejected"
            )
            if item.decision_level == "insufficient" and recommended_level == "insufficient":
                status = "insufficient"
            ordered_items.append(
                item.model_copy(
                    update={
                        "rank": index,
                        "decision_status": status,
                    }
                )
            )

        recommended_item = next(
            (item for item in ordered_items if item.decision_level == recommended_level),
            ordered_items[0] if ordered_items else None,
        )
        notes = [
            "Este artefato cobre o Passo 7 do KOA: generation of decision_list e ordered_decision_list.",
            "A v3 preserva as respostas deterministicas da v2 e agora as converte em alternativas decisorias explicitas.",
            f"Threshold ativo para alta criticidade: {threshold} fator(es) principal(is).",
            f"Fontes faltantes registradas na etapa anterior: {data_source_job.missing_count}.",
        ]

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        decision_list_path = job_dir / "decision_list.json"
        ordered_decision_list_path = job_dir / "ordered_decision_list.json"
        write_json(
            decision_list_path,
            {
                "job_id": job_id,
                "session_id": payload.session_id,
                "decision_list": [item.model_dump(mode="json") for item in ordered_items],
                "recommended_decision_item_id": recommended_item.decision_item_id if recommended_item else None,
                "notes": notes,
            },
        )
        write_json(
            ordered_decision_list_path,
            {
                "ordered_decision_item_ids": [item.decision_item_id for item in ordered_items],
            },
        )

        response = GenerateDecisionListJobResponse(
            job_id=job_id,
            status="completed",
            session_id=payload.session_id,
            user_intent_job_id=payload.user_intent_job_id,
            decision_logic_job_id=payload.decision_logic_job_id,
            data_source_analysis_job_id=payload.data_source_analysis_job_id,
            semantic_ground_job_id=payload.semantic_ground_job_id,
            answers_job_id=payload.answers_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            decision_list_path=str(decision_list_path),
            ordered_decision_list_path=str(ordered_decision_list_path),
            item_count=len(ordered_items),
            recommended_decision_item_id=recommended_item.decision_item_id if recommended_item else None,
            decision_list=ordered_items,
            ordered_decision_item_ids=[item.decision_item_id for item in ordered_items],
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateDecisionListJobResponse | None:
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
