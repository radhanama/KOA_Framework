from __future__ import annotations

from app.features.execute_onboarding.schemas import OnboardingJobResponse
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.workflows.jobs import ExecuteOnboardingJob, GenerateOntologyBootstrapJob
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2GovernedOnboardingPipelineService:
    """Executes structural onboarding, bootstrap, and governed onboarding."""

    def __init__(
        self,
        execute_onboarding_service: ExecuteOnboardingService,
        generate_ontology_bootstrap_service: GenerateOntologyBootstrapService,
    ) -> None:
        self.execute_onboarding_service = execute_onboarding_service
        self.generate_ontology_bootstrap_service = generate_ontology_bootstrap_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="governed_onboarding_cycle",
            jobs=[
                ExecuteOnboardingJob(service=self.execute_onboarding_service),
                GenerateOntologyBootstrapJob(service=self.generate_ontology_bootstrap_service),
                ExecuteOnboardingJob(
                    service=self.execute_onboarding_service,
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
