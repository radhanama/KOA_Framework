from __future__ import annotations

from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
from app.features.user_information_needs.service import UserInformationNeedsService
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
        user_information_needs_service: UserInformationNeedsService,
        formal_ontology_service: FormalOntologyService | None = None,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.formal_ontology_service = formal_ontology_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="semantic_pipeline",
            jobs=[
                ExtractSemanticRequirementsJob(
                    user_information_needs_service=self.user_information_needs_service,
                    formal_ontology_service=self.formal_ontology_service,
                ),
                GenerateSemanticBridgeJob(),
                GenerateKnowledgeBaseJob(),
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
