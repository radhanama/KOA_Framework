from __future__ import annotations

from app.core.io_utils import write_json
from app.features.extract_semantic_requirements.schemas import (
    SemanticRequirementsRequest,
)
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.workflows.pipeline import PipelineBox, PipelineJob


class ExtractSemanticRequirementsJob(PipelineJob):
    """v2 adapter job for semantic requirements extraction."""

    def __init__(self, service: ExtractSemanticRequirementsService) -> None:
        super().__init__("extract_semantic_requirements")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.session_id and box.get_ref("onboarding_job_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = SemanticRequirementsRequest(
            session_id=box.session_id or "",
            onboarding_job_id=str(box.get_ref("onboarding_job_id", "")),
            base_ontology_id=box.bootstrap_options.base_ontology_id,
            ontology_bootstrap_job_id=str(box.get_ref("ontology_bootstrap_job_id"))
            if box.get_ref("ontology_bootstrap_job_id")
            else None,
            ufo_projection_job_id=str(box.get_ref("ufo_projection_job_id"))
            if box.get_ref("ufo_projection_job_id")
            else None,
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="semantic_requirements_job_id",
        )
        box.set_artifact("extract_semantic_requirements.response", response)
        box.set_artifact("extract_semantic_requirements.job_id", response.job_id)
        box.set_artifact("extract_semantic_requirements.question_frames", response.question_frames)
        box.set_artifact(
            "extract_semantic_requirements.artifact_directory",
            response.artifact_directory,
        )

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "extract_semantic_requirements.result.json",
            response.model_dump(mode="json"),
        )
        return box
