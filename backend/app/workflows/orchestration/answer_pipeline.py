from __future__ import annotations

from app.features.generate_answers.schemas import GenerateAnswersJobResponse
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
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
        generate_semantic_ground_service: GenerateSemanticGroundService,
        generate_answers_service: GenerateAnswersService,
    ) -> None:
        self.generate_competency_questions_service = generate_competency_questions_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.generate_answers_service = generate_answers_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="answer_pipeline",
            jobs=[
                GenerateCompetencyQuestionsJob(service=self.generate_competency_questions_service),
                GenerateSemanticGroundJob(service=self.generate_semantic_ground_service),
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
