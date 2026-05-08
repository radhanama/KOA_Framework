from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_answers.schemas import GenerateAnswersRequest
from app.features.generate_answers.service import GenerateAnswersService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateAnswersJob(PipelineJob):
    """v2 adapter job for final answers generation."""

    def __init__(self, service: GenerateAnswersService) -> None:
        super().__init__("generate_answers")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("knowledge_base_id")
            and box.get_ref("competency_questions_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = GenerateAnswersRequest(
            knowledge_base_id=str(box.get_ref("knowledge_base_id", "")),
            competency_questions_job_id=str(box.get_ref("competency_questions_job_id", "")),
            session_id=box.session_id or "",
            ontology_bootstrap_job_id=str(box.get_ref("ontology_bootstrap_job_id"))
            if box.get_ref("ontology_bootstrap_job_id")
            else None,
            ufo_projection_job_id=str(box.get_ref("ufo_projection_job_id"))
            if box.get_ref("ufo_projection_job_id")
            else None,
            semantic_ground_job_id=str(box.get_ref("semantic_ground_job_id"))
            if box.get_ref("semantic_ground_job_id")
            else None,
            use_llm_enhancer=box.answer_options.use_llm_enhancer,
            enhancement_style=box.answer_options.enhancement_style,
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="answers_job_id",
        )
        box.set_artifact("generate_answers.response", response)
        box.set_artifact("generate_answers.job_id", response.job_id)
        box.set_artifact("generate_answers.answers", response.answers)
        box.set_artifact("generate_answers.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_answers.result.json",
            response.model_dump(mode="json"),
        )
        return box
