from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_semantic_bridge.schemas import SemanticBridgeRequest
from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateSemanticBridgeJob(PipelineJob):
    """v2 adapter job for semantic bridge generation."""

    def __init__(self, service: GenerateSemanticBridgeService) -> None:
        super().__init__("generate_semantic_bridge")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.get_ref("semantic_requirements_job_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = SemanticBridgeRequest(
            semantic_requirements_job_id=str(box.get_ref("semantic_requirements_job_id", ""))
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="semantic_bridge_job_id",
        )
        box.set_artifact("generate_semantic_bridge.response", response)
        box.set_artifact("generate_semantic_bridge.job_id", response.job_id)
        box.set_artifact("generate_semantic_bridge.criteria", response.criteria)
        box.set_artifact("generate_semantic_bridge.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_semantic_bridge.result.json",
            response.model_dump(mode="json"),
        )
        return box
