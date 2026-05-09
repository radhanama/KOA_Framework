"""KOA pipeline definition: the 17 sequential KOA jobs.

This file is intentionally small: it ONLY declares the ordered list of jobs
that make up the KOA pipeline. All extra concerns (threading, pause/resume,
state tracking, HTTP) live elsewhere.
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
from app.workflows.pipeline import Pipeline, PipelineBox


PAUSE_AFTER_STAGE = "epistemic_clarification_cycle"


def _has_open_clarifications(box: PipelineBox) -> bool:
    cycle = box.get_artifact("epistemic_clarification_cycle.response")
    if cycle is None:
        return False
    return any(prompt.status == "open" for prompt in cycle.prompts)


def koa_should_continue_after(stage_name: str, box: PipelineBox) -> bool:
    """Default pause predicate for KOA: stop after clarification if any prompt is open."""
    if stage_name != PAUSE_AFTER_STAGE:
        return True
    return not _has_open_clarifications(box)


class KoaPipeline(Pipeline):
    """The 17-stage KOA pipeline. Just a list of jobs."""

    name_default = "koa"

    def __init__(
        self,
        *,
        extract_user_intent_job: ExtractUserIntentJob,
        generate_decision_logic_job: GenerateDecisionLogicJob,
        analyze_data_sources_job: AnalyzeDataSourcesJob,
        execute_onboarding_job: ExecuteOnboardingJob,
        generate_ontology_bootstrap_job: GenerateOntologyBootstrapJob,
        execute_onboarding_governed_job: ExecuteOnboardingJob,
        generate_ufo_projection_job: GenerateUfoProjectionJob,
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
        super().__init__(
            name=self.name_default,
            jobs=[
                extract_user_intent_job,
                generate_decision_logic_job,
                analyze_data_sources_job,
                execute_onboarding_job,
                generate_ontology_bootstrap_job,
                execute_onboarding_governed_job,
                generate_ufo_projection_job,
                extract_semantic_requirements_job,
                generate_semantic_bridge_job,
                generate_knowledge_base_job,
                generate_semantic_ground_job,
                epistemic_clarification_cycle_job,
                generate_competency_questions_job,
                generate_answers_job,
                generate_decision_list_job,
                generate_decision_explanations_job,
                generate_decision_consistency_job,
            ],
        )

    @property
    def stage_names(self) -> list[str]:
        return [job.job_name for job in self.jobs]

    def subset(self, *, start: str | None = None, end: str | None = None) -> "KoaPipeline":
        """Return a derivative pipeline limited to jobs[start..end] (inclusive)."""
        names = self.stage_names
        i_start = names.index(start) if start else 0
        i_end = (names.index(end) + 1) if end else len(names)
        derivative = object.__new__(KoaPipeline)
        Pipeline.__init__(derivative, jobs=self.jobs[i_start:i_end], name=self.name)
        return derivative


__all__ = ["KoaPipeline", "PAUSE_AFTER_STAGE", "koa_should_continue_after"]
