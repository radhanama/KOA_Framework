"""KOA pipeline orchestrator: threading + pause/resume + state tracking.

This module wraps :class:`app.workflows.orchestration.koa_pipeline.KoaPipeline`
in a service that exposes a ``start``/``get_run``/``resume`` lifecycle. The
actual list of jobs lives in ``koa_pipeline.py``; everything here is purely
the orchestration layer.
"""
from __future__ import annotations

import threading
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from app.features.answer_enhancer.service import AnswerEnhancerService
from app.features.multiple_data_sources.service import MultipleDataSourcesService
from app.features.user_information_needs.service import UserInformationNeedsService
from app.features.formal_ontology.service import FormalOntologyService
from app.workflows.jobs.analyze_data_sources_job import AnalyzeDataSourcesJob
from app.workflows.jobs.epistemic_clarification_cycle_job import EpistemicClarificationCycleJob
from app.workflows.jobs.execute_onboarding_job import ExecuteOnboardingJob
from app.workflows.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob
from app.workflows.jobs.extract_user_intent_job import ExtractUserIntentJob
from app.workflows.jobs.generate_answers_job import GenerateAnswersJob
from app.workflows.jobs.generate_competency_questions_job import GenerateCompetencyQuestionsJob
from app.workflows.jobs.generate_decision_consistency_job import GenerateDecisionConsistencyJob
from app.workflows.jobs.generate_decision_explanations_job import GenerateDecisionExplanationsJob
from app.workflows.jobs.generate_decision_list_job import GenerateDecisionListJob
from app.workflows.jobs.generate_decision_logic_job import GenerateDecisionLogicJob
from app.workflows.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob
from app.workflows.jobs.generate_ontology_bootstrap_job import GenerateOntologyBootstrapJob
from app.workflows.jobs.generate_semantic_bridge_job import GenerateSemanticBridgeJob
from app.workflows.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob
from app.workflows.jobs.generate_ufo_projection_job import GenerateUfoProjectionJob
from app.workflows.orchestration.koa_pipeline import (
    PAUSE_AFTER_STAGE,
    KoaPipeline,
    koa_should_continue_after,
)
from app.workflows.pipeline import PipelineBox, PipelineRunner
from app.workflows.pipeline.runner import PipelineRunContext


KoaRunStatus = Literal["pending", "running", "paused", "completed", "error"]
KoaStageStatus = Literal["pending", "running", "completed", "skipped", "error"]


# ── Schemas ───────────────────────────────────────────────────────────────


class KoaRunRequest(BaseModel):
    session_id: str
    source_id: str
    file_paths: list[str] = Field(default_factory=list)
    base_ontology_id: str = "ufo_service_contract_v2"
    use_llm_disambiguation: bool = True
    disambiguation_mode: str = "auto"
    selection_strategy: str = "coverage_and_diversity"
    max_gold_contracts: int = 3
    use_llm_enhancer: bool = False
    enhancement_style: str = "detailed"


class KoaStageState(BaseModel):
    name: str
    status: KoaStageStatus = "pending"
    job_id: str | None = None
    artifact_directory: str | None = None
    summary: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class KoaRunStateResponse(BaseModel):
    run_id: str
    status: KoaRunStatus
    current_stage: str | None = None
    paused_reason: str | None = None
    error_message: str | None = None
    started_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None
    stages: list[KoaStageState]
    refs: dict[str, Any] = Field(default_factory=dict)
    open_clarification_count: int = 0


# ── Stage summary helpers ─────────────────────────────────────────────────


_STAGE_SUMMARIZERS: dict[str, Any] = {
    "extract_user_intent": lambda r: f"{r.question_count} explicit question(s) preserved.",
    "generate_decision_logic": lambda r: f"{r.criterion_count} criterion(s) and {r.rule_count} rule(s).",
    "analyze_data_sources": lambda r: f"{r.required_count} required, {r.missing_count} missing source(s).",
    "execute_onboarding": lambda r: f"{sum(c.clause_count for c in r.contracts)} clauses (structural).",
    "execute_onboarding_governed": lambda r: f"{len(r.alignment_issues)} alignment, {len(r.ambiguity_issues)} ambiguity issue(s).",
    "generate_ontology_bootstrap": lambda r: f"{len(r.selected_gold_contract_ids)} gold contract(s) selected.",
    "generate_ufo_projection": lambda r: f"{r.entity_count} formalized entit{'y' if r.entity_count == 1 else 'ies'}.",
    "extract_semantic_requirements": lambda r: f"{r.question_count} question frame(s) generated.",
    "generate_semantic_bridge": lambda r: f"{r.criterion_count} criterion(s) persisted.",
    "generate_knowledge_base": lambda r: f"{r.evidence_count} evidence item(s).",
    "generate_semantic_ground": lambda r: f"{r.link_count} formal link(s).",
    "epistemic_clarification_cycle": lambda r: f"{r.prompt_count} prompt(s), {r.resolved_prompt_count} resolved.",
    "generate_competency_questions": lambda r: f"{r.question_count} competency question(s).",
    "generate_answers": lambda r: f"{r.answer_count} base answer(s).",
    "generate_decision_list": lambda r: f"{r.item_count} decision alternative(s).",
    "generate_decision_explanations": lambda r: f"{r.explanation_count} item explanation(s).",
    "generate_decision_consistency": lambda r: f"Consistency status: {r.consistency_status}.",
}


def _summarize_stage(stage_name: str, response: Any) -> str | None:
    fn = _STAGE_SUMMARIZERS.get(stage_name)
    if fn is None or response is None:
        return None
    try:
        return fn(response)
    except Exception:
        return None


# ── Run record + store ────────────────────────────────────────────────────


@dataclass
class _KoaRunRecord:
    run_id: str
    request: KoaRunRequest
    box: PipelineBox
    stage_names: list[str]
    status: KoaRunStatus = "pending"
    current_stage: str | None = None
    paused_reason: str | None = None
    error_message: str | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: datetime | None = None
    stages: dict[str, KoaStageState] = field(default_factory=dict)
    open_clarification_count: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock)

    def __post_init__(self) -> None:
        if not self.stages:
            self.stages = {name: KoaStageState(name=name) for name in self.stage_names}


class KoaPipelineRunStore:
    def __init__(self) -> None:
        self._runs: dict[str, _KoaRunRecord] = {}
        self._lock = threading.Lock()

    def put(self, record: _KoaRunRecord) -> None:
        with self._lock:
            self._runs[record.run_id] = record

    def get(self, run_id: str) -> _KoaRunRecord | None:
        return self._runs.get(run_id)


_run_store: KoaPipelineRunStore | None = None


def get_koa_run_store() -> KoaPipelineRunStore:
    global _run_store
    if _run_store is None:
        _run_store = KoaPipelineRunStore()
    return _run_store


def _build_response(record: _KoaRunRecord) -> KoaRunStateResponse:
    return KoaRunStateResponse(
        run_id=record.run_id,
        status=record.status,
        current_stage=record.current_stage,
        paused_reason=record.paused_reason,
        error_message=record.error_message,
        started_at=record.started_at,
        updated_at=record.updated_at,
        completed_at=record.completed_at,
        stages=[record.stages[name] for name in record.stage_names],
        refs={
            ref: record.box.get_ref(ref)
            for ref in (
                "user_intent_job_id",
                "decision_logic_job_id",
                "data_source_analysis_job_id",
                "onboarding_job_id",
                "ontology_bootstrap_job_id",
                "governed_onboarding_job_id",
                "ufo_projection_job_id",
                "semantic_requirements_job_id",
                "semantic_bridge_job_id",
                "knowledge_base_job_id",
                "knowledge_base_id",
                "semantic_ground_job_id",
                "clarification_cycle_job_id",
                "competency_questions_job_id",
                "answers_job_id",
                "decision_list_job_id",
                "decision_explanations_job_id",
                "decision_consistency_job_id",
            )
        },
        open_clarification_count=record.open_clarification_count,
    )


# ── Service ───────────────────────────────────────────────────────────────


class KoaFullPipelineService:
    """Owns a KoaPipeline and exposes start / get_run / resume.

    Pause-after-clarification, threading, and per-stage state tracking live
    here. The list of jobs lives in :mod:`koa_pipeline`.
    """

    def __init__(
        self,
        *,
        store: KoaPipelineRunStore,
        # Sub-services needed only for ad-hoc onboarding job construction
        # (structural and governed onboarding share the same class):
        source_service: MultipleDataSourcesService,
        user_information_needs_service: UserInformationNeedsService,
        answer_enhancer_service: AnswerEnhancerService,
        formal_ontology_service: FormalOntologyService,
        # Pre-built jobs (one instance per stage):
        extract_user_intent_job: ExtractUserIntentJob,
        generate_decision_logic_job: GenerateDecisionLogicJob,
        analyze_data_sources_job: AnalyzeDataSourcesJob,
        extract_semantic_requirements_job: ExtractSemanticRequirementsJob,
        generate_semantic_bridge_job: GenerateSemanticBridgeJob,
        generate_knowledge_base_job: GenerateKnowledgeBaseJob,
        generate_semantic_ground_job: GenerateSemanticGroundJob,
        epistemic_clarification_cycle_job: EpistemicClarificationCycleJob,
        generate_competency_questions_job: GenerateCompetencyQuestionsJob,
        generate_answers_job: GenerateAnswersJob,
        generate_decision_list_job: GenerateDecisionListJob,
        generate_decision_explanations_job: GenerateDecisionExplanationsJob,
        generate_decision_consistency_job: GenerateDecisionConsistencyJob,
    ) -> None:
        self.store = store
        self.source_service = source_service
        self.user_information_needs_service = user_information_needs_service
        self.answer_enhancer_service = answer_enhancer_service
        self.formal_ontology_service = formal_ontology_service
        self.extract_user_intent_job = extract_user_intent_job
        self.generate_decision_logic_job = generate_decision_logic_job
        self.analyze_data_sources_job = analyze_data_sources_job
        self.extract_semantic_requirements_job = extract_semantic_requirements_job
        self.generate_semantic_bridge_job = generate_semantic_bridge_job
        self.generate_knowledge_base_job = generate_knowledge_base_job
        self.generate_semantic_ground_job = generate_semantic_ground_job
        self.epistemic_clarification_cycle_job = epistemic_clarification_cycle_job
        self.generate_competency_questions_job = generate_competency_questions_job
        self.generate_answers_job = generate_answers_job
        self.generate_decision_list_job = generate_decision_list_job
        self.generate_decision_explanations_job = generate_decision_explanations_job
        self.generate_decision_consistency_job = generate_decision_consistency_job

    def _build_pipeline(self) -> KoaPipeline:
        # Onboarding has two configurations (structural + governed) that reuse
        # the same job class with different artifact prefixes; build them here.
        structural = ExecuteOnboardingJob(
            source_service=self.source_service,
            user_information_needs_service=self.user_information_needs_service,
            answer_enhancer_service=self.answer_enhancer_service,
            governed_mode=False,
            artifact_prefix="execute_onboarding",
        )
        governed = ExecuteOnboardingJob(
            source_service=self.source_service,
            user_information_needs_service=self.user_information_needs_service,
            answer_enhancer_service=self.answer_enhancer_service,
            governed_mode=True,
            artifact_prefix="execute_onboarding_governed",
            job_name="execute_onboarding_governed",
        )
        bootstrap = GenerateOntologyBootstrapJob(formal_ontology_service=self.formal_ontology_service)
        ufo = GenerateUfoProjectionJob(formal_ontology_service=self.formal_ontology_service)

        return KoaPipeline(
            extract_user_intent_job=self.extract_user_intent_job,
            generate_decision_logic_job=self.generate_decision_logic_job,
            analyze_data_sources_job=self.analyze_data_sources_job,
            execute_onboarding_job=structural,
            generate_ontology_bootstrap_job=bootstrap,
            execute_onboarding_governed_job=governed,
            generate_ufo_projection_job=ufo,
            extract_semantic_requirements_job=self.extract_semantic_requirements_job,
            generate_semantic_bridge_job=self.generate_semantic_bridge_job,
            generate_knowledge_base_job=self.generate_knowledge_base_job,
            generate_semantic_ground_job=self.generate_semantic_ground_job,
            epistemic_clarification_cycle_job=self.epistemic_clarification_cycle_job,
            generate_competency_questions_job=self.generate_competency_questions_job,
            generate_answers_job=self.generate_answers_job,
            generate_decision_list_job=self.generate_decision_list_job,
            generate_decision_explanations_job=self.generate_decision_explanations_job,
            generate_decision_consistency_job=self.generate_decision_consistency_job,
        )

    def _build_initial_box(self, request: KoaRunRequest) -> PipelineBox:
        box = PipelineBox(
            session_id=request.session_id,
            source_id=request.source_id,
            file_paths=list(request.file_paths),
        )
        box.bootstrap_options.base_ontology_id = request.base_ontology_id
        box.bootstrap_options.selection_strategy = request.selection_strategy
        box.bootstrap_options.max_gold_contracts = request.max_gold_contracts
        box.onboarding_options.use_llm_disambiguation = request.use_llm_disambiguation
        box.onboarding_options.disambiguation_mode = request.disambiguation_mode
        box.answer_options.use_llm_enhancer = request.use_llm_enhancer
        box.answer_options.enhancement_style = request.enhancement_style
        return box

    # ── Public API ────────────────────────────────────────────────────────

    def start(self, request: KoaRunRequest) -> KoaRunStateResponse:
        pipeline = self._build_pipeline()
        box = self._build_initial_box(request)
        record = _KoaRunRecord(
            run_id=str(uuid4()),
            request=request,
            box=box,
            stage_names=pipeline.stage_names,
        )
        self.store.put(record)
        threading.Thread(
            target=self._execute_initial,
            args=(record, pipeline),
            daemon=True,
        ).start()
        return _build_response(record)

    def get_run(self, run_id: str) -> KoaRunStateResponse | None:
        record = self.store.get(run_id)
        return _build_response(record) if record else None

    def resume(self, run_id: str) -> KoaRunStateResponse | None:
        record = self.store.get(run_id)
        if record is None:
            return None
        if record.status != "paused":
            return _build_response(record)
        with record.lock:
            for stage_name in ("generate_semantic_ground", "epistemic_clarification_cycle"):
                stage = record.stages[stage_name]
                stage.status = "pending"
                stage.summary = None
                stage.error_message = None
                stage.started_at = None
                stage.completed_at = None
            record.status = "running"
            record.paused_reason = None
            record.error_message = None
            record.open_clarification_count = 0
            record.updated_at = datetime.now(timezone.utc)
        pipeline = self._build_pipeline()
        threading.Thread(
            target=self._execute_resume,
            args=(record, pipeline),
            daemon=True,
        ).start()
        return _build_response(record)

    # ── Internal execution ───────────────────────────────────────────────

    def _attach_listeners(self, record: _KoaRunRecord) -> None:
        record.box.instance_stage_listeners.clear()
        record.box.add_instance_stage_listener(
            lambda stage_name, job_id, response: self._on_stage_completed(record, stage_name, job_id, response)
        )

    def _on_stage_starting(self, record: _KoaRunRecord, stage_name: str) -> None:
        with record.lock:
            stage = record.stages.get(stage_name)
            if stage is None:
                return
            stage.status = "running"
            stage.started_at = datetime.now(timezone.utc)
            stage.error_message = None
            record.current_stage = stage_name
            record.updated_at = datetime.now(timezone.utc)

    def _on_stage_skipped(self, record: _KoaRunRecord, stage_name: str) -> None:
        with record.lock:
            stage = record.stages.get(stage_name)
            if stage is None:
                return
            stage.status = "skipped"
            stage.completed_at = datetime.now(timezone.utc)
            record.updated_at = stage.completed_at

    def _on_stage_completed(
        self,
        record: _KoaRunRecord,
        stage_name: str,
        job_id: str,
        response: Any,
    ) -> None:
        with record.lock:
            stage = record.stages.get(stage_name)
            if stage is None:
                return
            stage.status = "completed"
            stage.completed_at = datetime.now(timezone.utc)
            stage.summary = _summarize_stage(stage_name, response)
            stage.job_id = job_id or getattr(response, "job_id", None)
            stage.artifact_directory = getattr(response, "artifact_directory", None)
            record.updated_at = stage.completed_at

    def _run(self, record: _KoaRunRecord, pipeline: KoaPipeline) -> None:
        runner = PipelineRunner(pipeline)
        context = PipelineRunContext(pipeline_name=pipeline.name, run_id=record.run_id)
        runner.run(
            record.box,
            context=context,
            on_job_start=lambda stage_name: self._on_stage_starting(record, stage_name),
            on_job_skipped=lambda stage_name: self._on_stage_skipped(record, stage_name),
            should_continue_after=koa_should_continue_after,
        )

    def _check_pause(self, record: _KoaRunRecord) -> bool:
        cycle = record.box.get_artifact("epistemic_clarification_cycle.response")
        open_count = (
            sum(1 for prompt in cycle.prompts if prompt.status == "open") if cycle is not None else 0
        )
        record.open_clarification_count = open_count
        if open_count <= 0:
            return False
        with record.lock:
            record.status = "paused"
            record.paused_reason = (
                f"{open_count} open clarification prompt(s) require user input."
            )
            record.current_stage = None
            record.updated_at = datetime.now(timezone.utc)
        return True

    def _mark_completed(self, record: _KoaRunRecord) -> None:
        with record.lock:
            record.status = "completed"
            record.current_stage = None
            record.completed_at = datetime.now(timezone.utc)
            record.updated_at = record.completed_at

    def _mark_error(self, record: _KoaRunRecord, error: BaseException) -> None:
        with record.lock:
            record.status = "error"
            record.error_message = f"{error}"
            if record.current_stage and record.current_stage in record.stages:
                stage = record.stages[record.current_stage]
                stage.status = "error"
                stage.error_message = f"{error}"
                stage.completed_at = datetime.now(timezone.utc)
            record.updated_at = datetime.now(timezone.utc)
        traceback.print_exc()

    def _execute_initial(self, record: _KoaRunRecord, pipeline: KoaPipeline) -> None:
        try:
            self._attach_listeners(record)
            with record.lock:
                record.status = "running"
                record.error_message = None
                record.updated_at = datetime.now(timezone.utc)
            # The whole pipeline; KoaPipeline pauses itself after the
            # clarification stage when prompts remain open.
            self._run(record, pipeline)
            if self._check_pause(record):
                return
            self._mark_completed(record)
        except Exception as error:
            self._mark_error(record, error)

    def _execute_resume(self, record: _KoaRunRecord, pipeline: KoaPipeline) -> None:
        try:
            self._attach_listeners(record)
            # Re-run from semantic_ground onward via subset of the pipeline.
            self._run(record, pipeline.subset(start="generate_semantic_ground"))
            if self._check_pause(record):
                return
            self._mark_completed(record)
        except Exception as error:
            self._mark_error(record, error)


__all__ = [
    "KoaFullPipelineService",
    "KoaPipelineRunStore",
    "KoaRunRequest",
    "KoaRunStateResponse",
    "KoaStageState",
    "KoaStageStatus",
    "KoaRunStatus",
    "PAUSE_AFTER_STAGE",
    "get_koa_run_store",
]
