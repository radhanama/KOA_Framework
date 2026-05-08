from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_competency_questions.schemas import GenerateCompetencyQuestionsRequest
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateCompetencyQuestionsJob(PipelineJob):
    """v2 adapter job for competency question generation."""

    def __init__(self, service: GenerateCompetencyQuestionsService) -> None:
        super().__init__("generate_competency_questions")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.get_ref("knowledge_base_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = GenerateCompetencyQuestionsRequest(
            knowledge_base_id=str(box.get_ref("knowledge_base_id", ""))
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="competency_questions_job_id",
        )
        box.set_artifact("generate_competency_questions.response", response)
        box.set_artifact("generate_competency_questions.job_id", response.job_id)
        box.set_artifact("generate_competency_questions.questions", response.questions)
        box.set_artifact(
            "generate_competency_questions.artifact_directory",
            response.artifact_directory,
        )

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_competency_questions.result.json",
            response.model_dump(mode="json"),
        )
        return box
