from __future__ import annotations

from app.features.generate_answers.schemas import GenerateAnswersJobResponse
from app.workflows.jobs import (
    GenerateAnswersJob,
    GenerateCompetencyQuestionsJob,
    GenerateSemanticGroundJob,
)
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2AnswerPipelineService:
    """Executes competency questions, semantic ground, and answers generation."""

    def __init__(self) -> None:  # noqa: D401 - empty by design
        """No dependencies — services are accessed through static factories."""

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="answer_pipeline",
            jobs=[
                GenerateCompetencyQuestionsJob(),
                GenerateSemanticGroundJob(),
                GenerateAnswersJob(),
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
