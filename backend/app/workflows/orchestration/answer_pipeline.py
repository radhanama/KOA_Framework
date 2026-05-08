from __future__ import annotations

from app.features.domain_policy.service import DomainPolicyService
from app.features.generate_answers.schemas import GenerateAnswersJobResponse
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
from app.features.user_information_needs.service import UserInformationNeedsService
from app.workflows.jobs import (
    GenerateAnswersJob,
    GenerateCompetencyQuestionsJob,
    GenerateSemanticGroundJob,
)
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2AnswerPipelineService:
    """Executes competency questions, semantic ground, and answers generation."""

    def __init__(
        self,
        generate_competency_questions_service: GenerateCompetencyQuestionsService,
        generate_answers_service: GenerateAnswersService,
        user_information_needs_service: UserInformationNeedsService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.generate_competency_questions_service = generate_competency_questions_service
        self.generate_answers_service = generate_answers_service
        self.user_information_needs_service = user_information_needs_service
        self.domain_policy_service = domain_policy_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="answer_pipeline",
            jobs=[
                GenerateCompetencyQuestionsJob(service=self.generate_competency_questions_service),
                GenerateSemanticGroundJob(
                    user_information_needs_service=self.user_information_needs_service,
                    domain_policy_service=self.domain_policy_service,
                ),
                GenerateAnswersJob(service=self.generate_answers_service),
            ],
        )
        return runner.run(box)

    def start_job(self, box: PipelineBox) -> GenerateAnswersJobResponse:
        final_box, _result = self.run(box)
        response = final_box.result
        if not isinstance(response, GenerateAnswersJobResponse):
            raise ValueError(
                "v2 answer pipeline did not produce a GenerateAnswersJobResponse."
            )
        return response
