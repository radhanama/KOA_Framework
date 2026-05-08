from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_ufo_projection.schemas import GenerateUfoProjectionRequest
from app.features.generate_ufo_projection.service import GenerateUfoProjectionService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateUfoProjectionJob(PipelineJob):
    """v2 adapter job for UFO projection."""

    def __init__(self, service: GenerateUfoProjectionService) -> None:
        super().__init__("generate_ufo_projection")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.get_ref("onboarding_job_id")
            and box.get_ref("ontology_bootstrap_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = GenerateUfoProjectionRequest(
            onboarding_job_id=str(box.get_ref("onboarding_job_id", "")),
            ontology_bootstrap_job_id=str(box.get_ref("ontology_bootstrap_job_id", "")),
            base_ontology_id=box.bootstrap_options.base_ontology_id,
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="ufo_projection_job_id",
        )
        box.set_artifact("generate_ufo_projection.response", response)
        box.set_artifact("generate_ufo_projection.job_id", response.job_id)
        box.set_artifact("generate_ufo_projection.entities", response.entities)
        box.set_artifact("generate_ufo_projection.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_ufo_projection.result.json",
            response.model_dump(mode="json"),
        )
        return box
