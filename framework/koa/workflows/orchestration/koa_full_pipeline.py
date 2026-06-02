"""KOA pipeline orchestrator: threading + pause/resume + state tracking.

Wraps :class:`V2KoaPipelineService` (which owns the job list) in a service
that exposes a ``start``/``get_run``/``resume`` lifecycle. Per the framework
convention this orchestrator takes nothing in its constructor; it pulls the
underlying pipeline service through a static factory call and reads
everything else from the :class:`PipelineBox`.
"""
from __future__ import annotations

import threading
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from app.workflows.orchestration.koa_pipeline import V2KoaPipelineService
from app.workflows.pipeline import JobMetadata, PipelineBox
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
    pipeline_name: str = "koa"
    pipeline_schedule: list[JobMetadata] = Field(
        default_factory=list,
        description=(
            "Ordered job metadata for this run — the single source of truth "
            "the frontend uses to render the stepper, labels, and roles."
        ),
    )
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

_KNOWN_REFS = (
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
    pipeline_name: str = "koa"
    pipeline_schedule: list[JobMetadata] = field(default_factory=list)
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
        pipeline_name=record.pipeline_name,
        pipeline_schedule=list(record.pipeline_schedule),
        current_stage=record.current_stage,
        paused_reason=record.paused_reason,
        error_message=record.error_message,
        started_at=record.started_at,
        updated_at=record.updated_at,
        completed_at=record.completed_at,
        stages=[record.stages[name] for name in record.stage_names],
        refs={ref: record.box.get_ref(ref) for ref in _KNOWN_REFS},
        open_clarification_count=record.open_clarification_count,
    )


def _build_initial_box(request: KoaRunRequest) -> PipelineBox:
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


# ── Service ───────────────────────────────────────────────────────────────


class KoaFullPipelineService:
    """Owns the run lifecycle (start, get, resume) and the threading/state.

    Empty constructor by convention: the underlying :class:`V2KoaPipelineService`
    is built on demand and obtains its dependencies from static factories.
    Everything else lives on the :class:`PipelineBox`.
    """

    def __init__(self) -> None:  # noqa: D401 - empty by design
        """No dependencies — see module docstring."""
        self.store = get_koa_run_store()
        self._pipeline = V2KoaPipelineService()

    @property
    def pipeline(self) -> V2KoaPipelineService:
        return self._pipeline

    def _stages(self) -> list[str]:
        from app.workflows.orchestration.koa_pipeline import _build_jobs
        return [job.job_name for job in _build_jobs()]

    def _schedule(self) -> list[JobMetadata]:
        return self._pipeline.schedule()

    # ── Public API ────────────────────────────────────────────────────────

    def start(self, request: KoaRunRequest) -> KoaRunStateResponse:
        schedule = self._schedule()
        record = _KoaRunRecord(
            run_id=str(uuid4()),
            request=request,
            box=_build_initial_box(request),
            stage_names=[meta.slug for meta in schedule],
            pipeline_name=self._pipeline.PIPELINE_NAME,
            pipeline_schedule=schedule,
        )
        self.store.put(record)
        self._persist_schedule(record)
        threading.Thread(target=self._execute_initial, args=(record,), daemon=True).start()
        return _build_response(record)

    def _persist_schedule(self, record: _KoaRunRecord) -> None:
        """Snapshot the per-run pipeline schedule into the artifact store.

        Stored as a single artifact under the conventional key
        ``__pipeline_schedule__`` so the frontend can fetch it for any run
        without re-deriving from the live pipeline (which may change).
        """
        from app.core.artifact_store import get_artifact_store

        get_artifact_store().save(
            record.run_id,
            "__pipeline_schedule__",
            {
                "pipeline_name": record.pipeline_name,
                "jobs": [meta.model_dump(mode="json") for meta in record.pipeline_schedule],
            },
        )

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
        threading.Thread(target=self._execute_resume, args=(record,), daemon=True).start()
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

    def _context_for(self, record: _KoaRunRecord, name: str) -> PipelineRunContext:
        return PipelineRunContext(pipeline_name=name, run_id=record.run_id)

    def _execute_initial(self, record: _KoaRunRecord) -> None:
        try:
            self._attach_listeners(record)
            with record.lock:
                record.status = "running"
                record.error_message = None
                record.updated_at = datetime.now(timezone.utc)
            self._pipeline.run(
                record.box,
                on_job_start=lambda stage_name: self._on_stage_starting(record, stage_name),
                on_job_skipped=lambda stage_name: self._on_stage_skipped(record, stage_name),
                context=self._context_for(record, self._pipeline.PIPELINE_NAME),
            )
            if self._check_pause(record):
                return
            self._mark_completed(record)
        except Exception as error:
            self._mark_error(record, error)

    def _execute_resume(self, record: _KoaRunRecord) -> None:
        try:
            self._attach_listeners(record)
            self._pipeline.run_resume(
                record.box,
                on_job_start=lambda stage_name: self._on_stage_starting(record, stage_name),
                on_job_skipped=lambda stage_name: self._on_stage_skipped(record, stage_name),
                context=self._context_for(record, f"{self._pipeline.PIPELINE_NAME}_resume"),
            )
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
    "get_koa_run_store",
]
