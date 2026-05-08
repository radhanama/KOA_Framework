from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_semantic_ground.schemas import GenerateSemanticGroundRequest
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateSemanticGroundJob(PipelineJob):
    """v2 adapter job for semantic ground generation."""

    def __init__(self, service: GenerateSemanticGroundService) -> None:
        super().__init__("generate_semantic_ground")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("semantic_requirements_job_id")
            and box.get_ref("semantic_bridge_job_id")
            and box.get_ref("knowledge_base_id")
            and box.get_ref("ontology_bootstrap_job_id")
            and box.get_ref("ufo_projection_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = GenerateSemanticGroundRequest(
            session_id=box.session_id,
            semantic_requirements_job_id=str(box.get_ref("semantic_requirements_job_id", "")),
            semantic_bridge_job_id=str(box.get_ref("semantic_bridge_job_id", "")),
            knowledge_base_id=str(box.get_ref("knowledge_base_id", "")),
            ontology_bootstrap_job_id=str(box.get_ref("ontology_bootstrap_job_id", "")),
            ufo_projection_job_id=str(box.get_ref("ufo_projection_job_id", "")),
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="semantic_ground_job_id",
        )
        box.set_artifact("generate_semantic_ground.response", response)
        box.set_artifact("generate_semantic_ground.job_id", response.job_id)
        box.set_artifact("generate_semantic_ground.links", response.links)
        box.set_artifact("generate_semantic_ground.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_semantic_ground.result.json",
            response.model_dump(mode="json"),
        )
        return box
