from __future__ import annotations

from app.features.execute_onboarding.schemas import OnboardingJobResponse
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.workflows.jobs import ExecuteOnboardingJob
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2OnboardingPipelineService:
    """Executes onboarding through the v2 generic pipeline infrastructure."""

    def __init__(self, execute_onboarding_service: ExecuteOnboardingService) -> None:
        self.execute_onboarding_service = execute_onboarding_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="execute_onboarding",
            jobs=[ExecuteOnboardingJob(service=self.execute_onboarding_service)],
        )
        return runner.run(box)

    def start_job(self, box: PipelineBox) -> OnboardingJobResponse:
        final_box, _result = self.run(box)
        response = final_box.result
        if not isinstance(response, OnboardingJobResponse):
            raise ValueError("v2 onboarding pipeline did not produce an OnboardingJobResponse.")
        return response
