from __future__ import annotations

from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
from app.features.generate_knowledge_base.service import GenerateKnowledgeBaseService
from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.workflows.jobs import (
    ExtractSemanticRequirementsJob,
    GenerateKnowledgeBaseJob,
    GenerateSemanticBridgeJob,
)
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2SemanticPipelineService:
    """Executes requirements extraction, semantic bridge, and knowledge base generation."""

    def __init__(
        self,
        extract_semantic_requirements_service: ExtractSemanticRequirementsService,
        generate_semantic_bridge_service: GenerateSemanticBridgeService,
        generate_knowledge_base_service: GenerateKnowledgeBaseService,
    ) -> None:
        self.extract_semantic_requirements_service = extract_semantic_requirements_service
        self.generate_semantic_bridge_service = generate_semantic_bridge_service
        self.generate_knowledge_base_service = generate_knowledge_base_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="semantic_pipeline",
            jobs=[
                ExtractSemanticRequirementsJob(service=self.extract_semantic_requirements_service),
                GenerateSemanticBridgeJob(service=self.generate_semantic_bridge_service),
                GenerateKnowledgeBaseJob(service=self.generate_knowledge_base_service),
            ],
        )
        return runner.run(box)

    def start_job(self, box: PipelineBox) -> GenerateKnowledgeBaseJobResponse:
        final_box, _result = self.run(box)
        response = final_box.result
        if not isinstance(response, GenerateKnowledgeBaseJobResponse):
            raise ValueError(
                "v2 semantic pipeline did not produce a GenerateKnowledgeBaseJobResponse."
            )
        return response
