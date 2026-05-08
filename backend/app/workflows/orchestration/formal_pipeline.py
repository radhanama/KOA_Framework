from __future__ import annotations

from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_ufo_projection.schemas import GenerateUfoProjectionJobResponse
from app.workflows.jobs import GenerateUfoProjectionJob
from app.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineRunResult


class V2FormalPipelineService:
    """Executes the formal UFO projection stage inside the v2 pipeline architecture."""

    def __init__(self, formal_ontology_service: FormalOntologyService) -> None:
        self.formal_ontology_service = formal_ontology_service

    def run(self, box: PipelineBox) -> tuple[PipelineBox, PipelineRunResult]:
        runner = EricLeaoPipelineFactory.create_runner(
            name="formal_pipeline",
            jobs=[
                GenerateUfoProjectionJob(formal_ontology_service=self.formal_ontology_service)
            ],
        )
        return runner.run(box)

    def start_job(self, box: PipelineBox) -> GenerateUfoProjectionJobResponse:
        final_box, _result = self.run(box)
        response = final_box.result
        if not isinstance(response, GenerateUfoProjectionJobResponse):
            raise ValueError(
                "v2 formal pipeline did not produce a GenerateUfoProjectionJobResponse."
            )
        return response
