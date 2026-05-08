from __future__ import annotations

from app.features.answer_enhancer.service import AnswerEnhancerService
from app.features.execute_onboarding.schemas import OnboardingJobResponse
from app.features.formal_ontology.service import FormalOntologyService
from app.features.multiple_data_sources.service import MultipleDataSourcesService
from app.features.user_information_needs.service import UserInformationNeedsService
from app.workflows.jobs import ExecuteOnboardingJob, GenerateOntologyBootstrapJob
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2GovernedOnboardingPipelineService:
    """Executes structural onboarding, bootstrap, and governed onboarding."""

    def __init__(
        self,
        source_service: MultipleDataSourcesService,
        user_information_needs_service: UserInformationNeedsService,
        answer_enhancer_service: AnswerEnhancerService,
        formal_ontology_service: FormalOntologyService,
    ) -> None:
        self.source_service = source_service
        self.user_information_needs_service = user_information_needs_service
        self.answer_enhancer_service = answer_enhancer_service
        self.formal_ontology_service = formal_ontology_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="governed_onboarding_cycle",
            jobs=[
                ExecuteOnboardingJob(
                    source_service=self.source_service,
                    user_information_needs_service=self.user_information_needs_service,
                    answer_enhancer_service=self.answer_enhancer_service,
                ),
                GenerateOntologyBootstrapJob(
                    formal_ontology_service=self.formal_ontology_service,
                ),
                ExecuteOnboardingJob(
                    source_service=self.source_service,
                    user_information_needs_service=self.user_information_needs_service,
                    answer_enhancer_service=self.answer_enhancer_service,
                    job_name="execute_onboarding_governed",
                    artifact_prefix="execute_onboarding_governed",
                    governed_mode=True,
                ),
            ],
        )
        return runner.run(box)

    def start_job(self, box: PipelineBox) -> OnboardingJobResponse:
        final_box, _result = self.run(box)
        response = final_box.result
        if not isinstance(response, OnboardingJobResponse):
            raise ValueError(
                "v2 governed onboarding pipeline did not produce an OnboardingJobResponse."
            )
        return response
