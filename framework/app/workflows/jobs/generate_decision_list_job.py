from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.analyze_data_sources.schemas import GenerateDataSourceAnalysisJobResponse
from app.features.generate_answers.schemas import GenerateAnswersJobResponse
from app.features.generate_decision_list.schemas import (
    DecisionAlternativeArtifact,
    GenerateDecisionListJobResponse,
    GenerateDecisionListRequest,
)
from app.features.generate_decision_list import service as generate_decision_list_service
from app.features.generate_answers import service as generate_answers_service
from app.features.generate_semantic_ground import service as generate_semantic_ground_service
from app.features.generate_decision_logic import service as generate_decision_logic_service
from app.features.analyze_data_sources import service as analyze_data_sources_service
from app.features.generate_decision_logic.schemas import GenerateDecisionLogicJobResponse
from app.features.generate_semantic_ground.schemas import GenerateSemanticGroundJobResponse
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateDecisionListJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_decision_list",
        label="Decision list",
        summary="Explicit decision alternatives and ranking derived from grounded artifacts.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_decision_list")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_list")

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("answers_job_id")
            and box.get_ref("semantic_ground_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        from app.factories import get_user_information_needs_service

        session_id = box.session_id or ""

        session = get_user_information_needs_service().get_internal_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")

        answers_job = box.get_artifact("generate_answers.response")
        if answers_job is None:
            raise ValueError("generate_answers.response not found in box.")

        semantic_ground_job = box.get_artifact("generate_semantic_ground.response")
        if semantic_ground_job is None:
            raise ValueError("generate_semantic_ground.response not found in box.")

        decision_logic_job = box.get_artifact("generate_decision_logic.response")
        if decision_logic_job is None:
            raise ValueError("generate_decision_logic.response not found in box.")

        data_source_job = box.get_artifact("analyze_data_sources.response")
        if data_source_job is None:
            raise ValueError("analyze_data_sources.response not found in box.")

        link_by_criterion = {link.criterion_id: link for link in semantic_ground_job.links}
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
        signal_state = generate_decision_list_service.collect_signal_state(
            answers=answers_job.answers,
            signal_aliases=signal_aliases,
            link_by_criterion=link_by_criterion,
        )
        threshold = generate_decision_list_service.required_major_factor_count(semantic_ground_job.policy_snapshot)
        recommended_level = generate_decision_list_service.resolve_recommended_level(signal_state, threshold)
        open_gap_ids = sorted({gap.gap_id for gap in semantic_ground_job.gaps})

        decision_items = [
            generate_decision_list_service.build_decision_item(
                decision_level="critical",
                decision_label="Criticidade critica",
                support_score=generate_decision_list_service.score_critical(signal_state),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            generate_decision_list_service.build_decision_item(
                decision_level="high",
                decision_label="Criticidade alta",
                support_score=generate_decision_list_service.score_high(signal_state, threshold),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            generate_decision_list_service.build_decision_item(
                decision_level="medium",
                decision_label="Criticidade media",
                support_score=generate_decision_list_service.score_medium(signal_state),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            generate_decision_list_service.build_decision_item(
                decision_level="low",
                decision_label="Criticidade baixa",
                support_score=generate_decision_list_service.score_low(signal_state),
                signal_state=signal_state,
                open_gap_ids=open_gap_ids,
            ),
            generate_decision_list_service.build_decision_item(
                decision_level="insufficient",
                decision_label="Evidencia insuficiente para classificar",
                support_score=generate_decision_list_service.score_insufficient(signal_state, len(open_gap_ids)),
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
                item.model_copy(update={"rank": index, "decision_status": status})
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
                "session_id": session_id,
                "decision_list": [item.model_dump(mode="json") for item in ordered_items],
                "recommended_decision_item_id": recommended_item.decision_item_id if recommended_item else None,
                "notes": notes,
            },
        )
        write_json(
            ordered_decision_list_path,
            {"ordered_decision_item_ids": [item.decision_item_id for item in ordered_items]},
        )

        response = GenerateDecisionListJobResponse(
            job_id=job_id,
            status="completed",
            session_id=session_id,
            user_intent_job_id=str(box.get_ref("user_intent_job_id", "")),
            decision_logic_job_id=str(box.get_ref("decision_logic_job_id", "")),
            data_source_analysis_job_id=str(box.get_ref("data_source_analysis_job_id", "")),
            semantic_ground_job_id=str(box.get_ref("semantic_ground_job_id", "")),
            answers_job_id=str(box.get_ref("answers_job_id", "")),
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
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="decision_list_job_id",
        )
        box.set_artifact("generate_decision_list.response", response)
        box.set_artifact("generate_decision_list.job_id", response.job_id)
        return box

    def start_job(self, request: GenerateDecisionListRequest) -> GenerateDecisionListJobResponse:
        store = get_artifact_store()

        data = store.load_by_job_id(request.answers_job_id)
        if data is not None:
            answers_resp = GenerateAnswersJobResponse.model_validate(data)
        else:
            answers_resp = generate_answers_service.get_job(request.answers_job_id)
            if answers_resp is None:
                raise ValueError(f"Answers job '{request.answers_job_id}' was not found.")

        data = store.load_by_job_id(request.semantic_ground_job_id)
        if data is not None:
            ground_resp = GenerateSemanticGroundJobResponse.model_validate(data)
        else:
            ground_resp = generate_semantic_ground_service.get_job(request.semantic_ground_job_id)
            if ground_resp is None:
                raise ValueError(f"Semantic ground job '{request.semantic_ground_job_id}' was not found.")

        data = store.load_by_job_id(request.decision_logic_job_id)
        if data is not None:
            logic_resp = GenerateDecisionLogicJobResponse.model_validate(data)
        else:
            logic_resp = generate_decision_logic_service.get_job(request.decision_logic_job_id)
            if logic_resp is None:
                raise ValueError(f"Decision logic job '{request.decision_logic_job_id}' was not found.")

        data = store.load_by_job_id(request.data_source_analysis_job_id)
        if data is not None:
            source_resp = GenerateDataSourceAnalysisJobResponse.model_validate(data)
        else:
            source_resp = analyze_data_sources_service.get_job(request.data_source_analysis_job_id)
            if source_resp is None:
                raise ValueError(f"Data source analysis job '{request.data_source_analysis_job_id}' was not found.")

        box = PipelineBox()
        box.session_id = request.session_id
        box.set_artifact("generate_answers.response", answers_resp)
        box.set_ref("answers_job_id", request.answers_job_id)
        box.set_artifact("generate_semantic_ground.response", ground_resp)
        box.set_ref("semantic_ground_job_id", request.semantic_ground_job_id)
        box.set_artifact("generate_decision_logic.response", logic_resp)
        box.set_ref("decision_logic_job_id", request.decision_logic_job_id)
        box.set_artifact("analyze_data_sources.response", source_resp)
        box.set_ref("data_source_analysis_job_id", request.data_source_analysis_job_id)
        if request.user_intent_job_id:
            box.set_ref("user_intent_job_id", request.user_intent_job_id)

        self.execute(box)
        response = box.get_artifact("generate_decision_list.response")
        if not isinstance(response, GenerateDecisionListJobResponse):
            raise ValueError("Job did not produce a GenerateDecisionListJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateDecisionListJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDecisionListJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateDecisionListJobResponse.model_validate(read_json(path, {}))
