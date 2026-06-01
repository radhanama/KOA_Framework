from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar


@dataclass(slots=True)
class PipelineReferences:
    """Canonical ids produced and consumed by the v2 pipeline graph."""

    onboarding_job_id: str | None = None
    structural_onboarding_job_id: str | None = None
    governed_onboarding_job_id: str | None = None
    ontology_bootstrap_job_id: str | None = None
    ufo_projection_job_id: str | None = None
    semantic_requirements_job_id: str | None = None
    semantic_bridge_job_id: str | None = None
    knowledge_base_job_id: str | None = None
    knowledge_base_id: str | None = None
    competency_questions_job_id: str | None = None
    semantic_ground_job_id: str | None = None
    answers_job_id: str | None = None


@dataclass(slots=True)
class OnboardingOptions:
    """Execution options for structural/governed onboarding."""

    governed_mode: bool = False
    use_llm_disambiguation: bool = True
    disambiguation_mode: str = "auto"


@dataclass(slots=True)
class BootstrapOptions:
    """Execution options for ontology bootstrap."""

    base_ontology_id: str = "ufo_service_contract_v2"
    selection_strategy: str = "coverage_and_diversity"
    max_gold_contracts: int = 3
    # Max records per production type used for the cheap bootstrap pass.
    # PrepareKoaSourceJob reads this and populates box.artifacts["bootstrap_file_paths"]
    # with a stratified sample; ExecuteOnboardingJob uses those paths (non-governed mode).
    # Set to 0 to use all records for bootstrap (disables sampling).
    sample_per_tipo: int = 20


@dataclass(slots=True)
class AnswerOptions:
    """Execution options for answer generation."""

    use_llm_enhancer: bool = False
    enhancement_style: str = "detailed"


@dataclass(slots=True)
class PipelineStageState:
    """State emitted by a concrete pipeline stage."""

    job_id: str
    artifact_directory: str | None = None
    response: Any = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PipelineBox:
    """Typed state container shared by v2 pipeline jobs."""

    # Class-level listeners called after every record_stage(). Thread-safe for reads;
    # register listeners at app startup before handling requests.
    _stage_listeners: ClassVar[list[Callable[[str, str, Any], None]]] = []
    # Called on every set_artifact(key, value) as listener(run_id, key, value).
    _artifact_listeners: ClassVar[list[Callable[[str, str, Any], None]]] = []
    # Hooks called once at the end of ``__post_init__`` so projects can
    # inject case-specific defaults (heuristics, condition maps, labels…)
    # into ``artifacts`` without modifying framework code.
    _post_init_hooks: ClassVar[list[Callable[["PipelineBox"], None]]] = []

    @classmethod
    def add_stage_listener(cls, callback: Callable[[str, str, Any], None]) -> None:
        """Register a listener(job_name, job_id, response) called on every stage completion."""
        cls._stage_listeners.append(callback)

    @classmethod
    def add_artifact_listener(cls, callback: Callable[[str, str, Any], None]) -> None:
        """Register a listener(run_id, artifact_key, value) called on every set_artifact."""
        cls._artifact_listeners.append(callback)

    @classmethod
    def add_post_init_hook(cls, callback: Callable[["PipelineBox"], None]) -> None:
        """Register a hook(box) run once after each ``PipelineBox`` is built.

        Projects use this to populate the Box with case-specific defaults
        (e.g. ``heuristic_concepts``, ``condition_map``, customer label)
        without the framework knowing about any particular case.
        """
        cls._post_init_hooks.append(callback)

    pipeline_name: str = ""
    run_id: str = ""
    root_artifact_dir: Path | None = None
    run_artifact_dir: Path | None = None

    session_id: str | None = None
    source_id: str | None = None
    file_paths: list[str] = field(default_factory=list)

    provider: str | None = None
    llm_model: str | None = None
    has_api_key: bool = False

    # Optional legacy/instance-specific fields used by quempuc enrichment jobs.
    # These were the v1 Box surface (output_dir, llm_model_name, etc.) — kept
    # here so domain jobs don't need a separate compatibility class.
    output_dir: str | None = None
    input_dir: str | None = None
    llm_model_name: str | None = None
    language: str = "pt"
    domain: str = ""

    refs: PipelineReferences = field(default_factory=PipelineReferences)
    onboarding_options: OnboardingOptions = field(default_factory=OnboardingOptions)
    bootstrap_options: BootstrapOptions = field(default_factory=BootstrapOptions)
    answer_options: AnswerOptions = field(default_factory=AnswerOptions)
    stages: dict[str, PipelineStageState] = field(default_factory=dict)

    upstream_jobs: dict[str, str] = field(default_factory=dict)
    artifacts: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    skipped_jobs: list[str] = field(default_factory=list)
    result: Any = None
    # Per-instance listeners called on every record_stage(). Use add_instance_stage_listener.
    instance_stage_listeners: list[Callable[[str, str, Any], None]] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Invoke registered post-init hooks so projects can wire defaults."""
        for hook in PipelineBox._post_init_hooks:
            try:
                hook(self)
            except Exception:
                pass

    def add_instance_stage_listener(self, callback: Callable[[str, str, Any], None]) -> None:
        """Register a listener(stage_name, job_id, response) for THIS box only."""
        self.instance_stage_listeners.append(callback)

    def set_artifact(self, key: str, value: Any) -> None:
        self.artifacts[key] = value
        for listener in self._artifact_listeners:
            try:
                listener(self.run_id, key, value)
            except Exception:
                pass

    def get_artifact(self, key: str, default: Any = None) -> Any:
        return self.artifacts.get(key, default)

    def get_ref(self, name: str, default: Any = None) -> Any:
        value = getattr(self.refs, name, None)
        if value is not None:
            return value
        return self.metadata.get(name, default)

    def set_ref(self, name: str, value: Any) -> None:
        if hasattr(self.refs, name):
            setattr(self.refs, name, value)
        self.metadata[name] = value

    def record_stage(
        self,
        stage_name: str,
        *,
        job_id: str,
        artifact_directory: str | None = None,
        response: Any = None,
        ref_name: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Record a completed stage in the canonical Box state."""

        self.result = response
        self.stages[stage_name] = PipelineStageState(
            job_id=job_id,
            artifact_directory=artifact_directory,
            response=response,
            data=dict(data or {}),
        )
        self.upstream_jobs[stage_name] = job_id
        self.set_ref(ref_name or f"{stage_name}_job_id", job_id)
        if artifact_directory:
            self.metadata[f"{stage_name}_artifact_directory"] = artifact_directory

        for listener in self._stage_listeners:
            try:
                listener(stage_name, job_id, response)
            except Exception:
                pass

        for instance_listener in self.instance_stage_listeners:
            try:
                instance_listener(stage_name, job_id, response)
            except Exception:
                pass

    def require_run_directory(self) -> Path:
        if self.run_artifact_dir is None:
            raise ValueError("PipelineBox.run_artifact_dir is not configured.")
        return self.run_artifact_dir
