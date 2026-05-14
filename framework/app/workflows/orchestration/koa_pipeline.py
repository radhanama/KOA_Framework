"""KOA pipeline.

Mirrors the shape of :class:`V2OnboardingBootstrapPipelineService`: a thin
service whose only job is to assemble the ordered list of pipeline jobs and
hand the box off to :class:`EricLeaoPipelineFactory`.

Per the KOA framework convention, this service takes nothing in its
constructor. All services it needs are obtained through static factory
functions in :mod:`app.factories`; everything the jobs themselves need is
read from the :class:`PipelineBox`.
"""
from __future__ import annotations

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
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob
from app.workflows.pipeline.runner import PipelineRunContext, PipelineRunResult


PAUSE_AFTER_STAGE = "epistemic_clarification_cycle"


def _has_open_clarifications(box: PipelineBox) -> bool:
    cycle = box.get_artifact("epistemic_clarification_cycle.response")
    if cycle is None:
        return False
    return any(prompt.status == "open" for prompt in cycle.prompts)


def koa_should_continue_after(stage_name: str, box: PipelineBox) -> bool:
    """Pause predicate: stop after clarification when prompts remain open."""
    if stage_name != PAUSE_AFTER_STAGE:
        return True
    return not _has_open_clarifications(box)


def _build_jobs() -> list[PipelineJob]:
    """The 17 KOA jobs, in execution order. Single source of truth.

    Jobs take no constructor arguments: they pull the services they need
    through static factories (lazy, on first use) and read everything else
    from the :class:`PipelineBox`.
    """
    return [
        ExtractUserIntentJob(),
        GenerateDecisionLogicJob(),
        AnalyzeDataSourcesJob(),
        ExecuteOnboardingJob(
            governed_mode=False,
            artifact_prefix="execute_onboarding",
        ),
        GenerateOntologyBootstrapJob(),
        ExecuteOnboardingJob(
            governed_mode=True,
            artifact_prefix="execute_onboarding_governed",
            job_name="execute_onboarding_governed",
        ),
        GenerateUfoProjectionJob(),
        ExtractSemanticRequirementsJob(),
        GenerateSemanticBridgeJob(),
        GenerateKnowledgeBaseJob(),
        GenerateSemanticGroundJob(),
        EpistemicClarificationCycleJob(),
        GenerateCompetencyQuestionsJob(),
        GenerateAnswersJob(),
        GenerateDecisionListJob(),
        GenerateDecisionExplanationsJob(),
        GenerateDecisionConsistencyJob(),
    ]


class V2KoaPipelineService:
    """Runs the full KOA pipeline through the v2 generic pipeline infrastructure.

    Same shape as :class:`V2OnboardingBootstrapPipelineService`: an empty
    constructor and a ``run(box)`` method that delegates to
    :class:`EricLeaoPipelineFactory`. Anything a job needs comes from the box.
    """

    PIPELINE_NAME = "koa"

    def __init__(self) -> None:  # noqa: D401 - empty by design
        """No dependencies: services are obtained through static factories."""

    def schedule(self) -> list[JobMetadata]:
        """Ordered metadata for the full KOA pipeline — frontend stepper source."""
        return [job.metadata() for job in _build_jobs()]

    def run(
        self,
        box: PipelineBox,
        *,
        on_job_start=None,
        on_job_skipped=None,
        should_continue_after=koa_should_continue_after,
        context: PipelineRunContext | None = None,
        jobs: list[PipelineJob] | None = None,
        pipeline_name: str | None = None,
    ) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name=pipeline_name or self.PIPELINE_NAME,
            jobs=jobs if jobs is not None else _build_jobs(),
        )
        return runner.run(
            box,
            context=context,
            on_job_start=on_job_start,
            on_job_skipped=on_job_skipped,
            should_continue_after=should_continue_after,
        )

    def run_resume(
        self,
        box: PipelineBox,
        *,
        on_job_start=None,
        on_job_skipped=None,
        context: PipelineRunContext | None = None,
    ) -> tuple[PipelineBox, PipelineRunResult]:
        """Resume execution from semantic_ground onward (used after clarifications)."""
        all_jobs = _build_jobs()
        names = [job.job_name for job in all_jobs]
        start_index = names.index("generate_semantic_ground")
        return self.run(
            box,
            on_job_start=on_job_start,
            on_job_skipped=on_job_skipped,
            should_continue_after=koa_should_continue_after,
            context=context,
            jobs=all_jobs[start_index:],
            pipeline_name=f"{self.PIPELINE_NAME}_resume",
        )


__all__ = [
    "PAUSE_AFTER_STAGE",
    "V2KoaPipelineService",
    "koa_should_continue_after",
]
