from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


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

    def set_artifact(self, key: str, value: Any) -> None:
        self.artifacts[key] = value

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

    def require_run_directory(self) -> Path:
        if self.run_artifact_dir is None:
            raise ValueError("PipelineBox.run_artifact_dir is not configured.")
        return self.run_artifact_dir
