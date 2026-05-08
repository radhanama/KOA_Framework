from __future__ import annotations

from app.core.io_utils import write_json
from app.features.execute_onboarding.schemas import OnboardingJobResponse, OnboardingRequest
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.workflows.pipeline import PipelineBox, PipelineJob


class ExecuteOnboardingJob(PipelineJob):
    """v2 adapter job for the existing onboarding service."""

    def __init__(
        self,
        service: ExecuteOnboardingService,
        *,
        job_name: str = "execute_onboarding",
        artifact_prefix: str = "execute_onboarding",
        governed_mode: bool | None = None,
    ) -> None:
        super().__init__(job_name)
        self.service = service
        self.artifact_prefix = artifact_prefix
        self.governed_mode = governed_mode

    def validate(self, box: PipelineBox) -> bool:
        if not box.source_id:
            return False
        if box.file_paths:
            return True
        source = self.service.source_service.registry.get(box.source_id)
        return bool(source and source.selected_file_paths)

    def execute(self, box: PipelineBox) -> PipelineBox:
        payload = self._build_request(box)
        response = self.service.start_job(payload)

        ref_name = f"{self.artifact_prefix}_job_id"
        if self.artifact_prefix == "execute_onboarding":
            ref_name = "onboarding_job_id"
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name=ref_name,
        )
        if self.artifact_prefix == "execute_onboarding":
            box.set_ref("structural_onboarding_job_id", response.job_id)
            box.metadata["onboarding_artifact_directory"] = response.artifact_directory
        if self.artifact_prefix == "execute_onboarding_governed":
            box.set_ref("governed_onboarding_job_id", response.job_id)
            box.set_ref("onboarding_job_id", response.job_id)
        box.set_artifact(f"{self.artifact_prefix}.response", response)
        box.set_artifact(f"{self.artifact_prefix}.job_id", response.job_id)
        box.set_artifact(f"{self.artifact_prefix}.contracts", response.contracts)
        box.set_artifact(f"{self.artifact_prefix}.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / f"{self.artifact_prefix}.result.json",
            response.model_dump(mode="json"),
        )
        return box

    def _build_request(self, box: PipelineBox) -> OnboardingRequest:
        return OnboardingRequest(
            source_id=box.source_id or "",
            file_paths=list(box.file_paths),
            session_id=box.session_id,
            use_llm_disambiguation=box.onboarding_options.use_llm_disambiguation,
            ontology_bootstrap_job_id=box.upstream_jobs.get("generate_ontology_bootstrap")
            or box.get_ref("ontology_bootstrap_job_id"),
            governed_mode=(
                self.governed_mode
                if self.governed_mode is not None
                else box.onboarding_options.governed_mode
            ),
            disambiguation_mode=box.onboarding_options.disambiguation_mode,
        )
