from __future__ import annotations

from app.core.io_utils import write_json
from app.features.generate_ontology_bootstrap.schemas import (
    GenerateOntologyBootstrapJobResponse,
    GenerateOntologyBootstrapRequest,
)
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateOntologyBootstrapJob(PipelineJob):
    """v2 adapter job for the existing ontology bootstrap service."""

    def __init__(self, service: GenerateOntologyBootstrapService) -> None:
        super().__init__("generate_ontology_bootstrap")
        self.service = service

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.upstream_jobs.get("execute_onboarding")
            or box.get_ref("onboarding_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = self._build_request(box)
        response = self.service.start_job(payload)

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="ontology_bootstrap_job_id",
        )
        box.set_artifact("generate_ontology_bootstrap.response", response)
        box.set_artifact("generate_ontology_bootstrap.job_id", response.job_id)
        box.set_artifact("generate_ontology_bootstrap.summary", response.summary)
        box.set_artifact(
            "generate_ontology_bootstrap.artifact_directory",
            response.artifact_directory,
        )

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_ontology_bootstrap.result.json",
            response.model_dump(mode="json"),
        )
        return box

    def _build_request(self, box: PipelineBox) -> GenerateOntologyBootstrapRequest:
        onboarding_job_id = (
            box.upstream_jobs.get("execute_onboarding")
            or str(box.get_ref("onboarding_job_id", ""))
        )
        return GenerateOntologyBootstrapRequest(
            onboarding_job_id=onboarding_job_id,
            base_ontology_id=box.bootstrap_options.base_ontology_id,
            selection_strategy=box.bootstrap_options.selection_strategy,
            max_gold_contracts=box.bootstrap_options.max_gold_contracts,
        )
