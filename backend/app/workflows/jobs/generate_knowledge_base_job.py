from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseRequest
from app.features.generate_knowledge_base.service import GenerateKnowledgeBaseService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateKnowledgeBaseJob(PipelineJob):
    """v2 adapter job for knowledge base generation."""

    def __init__(self, service: GenerateKnowledgeBaseService) -> None:
        super().__init__("generate_knowledge_base")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.get_ref("onboarding_job_id")
            and box.get_ref("semantic_bridge_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = GenerateKnowledgeBaseRequest(
            onboarding_job_id=str(box.get_ref("onboarding_job_id", "")),
            semantic_bridge_job_id=str(box.get_ref("semantic_bridge_job_id", "")),
        )
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="knowledge_base_job_id",
        )
        box.set_ref("knowledge_base_id", response.knowledge_base_id)
        box.set_artifact("generate_knowledge_base.response", response)
        box.set_artifact("generate_knowledge_base.job_id", response.job_id)
        box.set_artifact("generate_knowledge_base.knowledge_base_id", response.knowledge_base_id)
        box.set_artifact("generate_knowledge_base.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_knowledge_base.result.json",
            response.model_dump(mode="json"),
        )
        return box
