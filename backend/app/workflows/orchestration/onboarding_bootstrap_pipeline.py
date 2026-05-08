from __future__ import annotations

from app.features.generate_ontology_bootstrap.schemas import GenerateOntologyBootstrapJobResponse
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.workflows.jobs import ExecuteOnboardingJob, GenerateOntologyBootstrapJob
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2OnboardingBootstrapPipelineService:
    """Executes onboarding followed by ontology bootstrap in the v2 pipeline."""

    def __init__(
        self,
        execute_onboarding_service: ExecuteOnboardingService,
        generate_ontology_bootstrap_service: GenerateOntologyBootstrapService,
    ) -> None:
        self.execute_onboarding_service = execute_onboarding_service
        self.generate_ontology_bootstrap_service = generate_ontology_bootstrap_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="onboarding_bootstrap",
            jobs=[
                ExecuteOnboardingJob(service=self.execute_onboarding_service),
                GenerateOntologyBootstrapJob(service=self.generate_ontology_bootstrap_service),
            ],
        )
        return runner.run(box)

    def start_job(self, box: PipelineBox) -> GenerateOntologyBootstrapJobResponse:
        final_box, _result = self.run(box)
        response = final_box.result
        if not isinstance(response, GenerateOntologyBootstrapJobResponse):
            raise ValueError(
                "v2 onboarding+bootstrap pipeline did not produce a GenerateOntologyBootstrapJobResponse."
            )
        return response
