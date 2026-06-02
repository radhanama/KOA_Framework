from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from koa.features.formal_ontology.service import FormalOntologyService
from koa.features.generate_ufo_projection.schemas import (
    GenerateUfoProjectionJobResponse,
    GenerateUfoProjectionRequest,
    UfoProjectionEntity,
    UfoProjectionRelation,
)
from koa.features.generate_ufo_projection.service import GenerateUfoProjectionService
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateUfoProjectionJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_ufo_projection",
        label="UFO projection",
        summary="Explicit projection of contracts onto the fixed UFO ontology.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_ufo_projection")
        self.domain = GenerateUfoProjectionService()
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ufo_projection")

    @property
    def formal_ontology_service(self) -> FormalOntologyService:
        from koa.factories import get_formal_ontology_service
        return get_formal_ontology_service()

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.get_ref("onboarding_job_id")
            and box.get_ref("ontology_bootstrap_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        # governed onboarding runs before this step; use it if available
        onboarding_job = (
            box.get_artifact("execute_onboarding_governed.response")
            or box.get_artifact("execute_onboarding.response")
        )
        if onboarding_job is None:
            raise ValueError("No onboarding response found in box.")

        bootstrap_response = box.get_artifact("generate_ontology_bootstrap.response")
        if bootstrap_response is None:
            raise ValueError("generate_ontology_bootstrap.response not found in box.")

        base_ontology_id = box.bootstrap_options.base_ontology_id
        base_ontology = self.formal_ontology_service.get_base_ontology(base_ontology_id)
        if base_ontology is None:
            raise ValueError(f"Base ontology '{base_ontology_id}' was not found.")

        entities: list[UfoProjectionEntity] = []
        relations: list[UfoProjectionRelation] = []
        for contract in onboarding_job.contracts:
            model = ContractModelArtifact.model_validate(
                read_json(Path(contract.contract_model_path), default={})
            )
            contract_entities, contract_relations = self.domain.project_contract(model)
            entities.extend(contract_entities)
            relations.extend(contract_relations)

        job_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        projection_json_path = job_dir / "ufo_projection.json"
        projection_prolog_path = job_dir / "ufo_projection.pl"
        mapping_report_path = job_dir / "ufo_mapping_report.json"

        notes = [
            "The UFO projection now materializes parties, roles, rights, duties, permissions, and service commitments in addition to contract relators and legal moments.",
            "This gives the framework a richer ontology population layer aligned with the thesis-level expectation of formal semantic construction.",
        ]
        projection_payload = {
            "base_ontology": base_ontology.record.model_dump(mode="json"),
            "entities": [entity.model_dump(mode="json") for entity in entities],
            "relations": [relation.model_dump(mode="json") for relation in relations],
            "notes": notes,
        }
        write_json(projection_json_path, projection_payload)
        prolog_content = self.domain.build_prolog(entities, relations)
        projection_prolog_path.write_text(prolog_content, encoding="utf-8")
        mapping_report = {
            "entity_count": len(entities),
            "relation_count": len(relations),
            "base_ontology_id": base_ontology_id,
            "bootstrap_job_id": bootstrap_response.job_id,
            "entity_type_breakdown": self.domain.count_entities(entities),
            "relation_type_breakdown": self.domain.count_relations(relations),
        }
        write_json(mapping_report_path, mapping_report)

        onboarding_job_id = str(box.get_ref("onboarding_job_id", ""))
        ontology_bootstrap_job_id = str(box.get_ref("ontology_bootstrap_job_id", ""))
        response = GenerateUfoProjectionJobResponse(
            job_id=job_id,
            status="completed",
            onboarding_job_id=onboarding_job_id,
            ontology_bootstrap_job_id=ontology_bootstrap_job_id,
            base_ontology_id=base_ontology_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            ufo_projection_path=str(projection_json_path),
            ufo_projection_prolog_path=str(projection_prolog_path),
            mapping_report_path=str(mapping_report_path),
            entity_count=len(entities),
            entities=entities,
            relations=relations,
            mapping_report=mapping_report,
            ufo_projection_prolog_content=prolog_content,
            notes=notes,
        )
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

        return box

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: GenerateUfoProjectionRequest) -> GenerateUfoProjectionJobResponse:
        from koa.features.execute_onboarding.schemas import OnboardingJobResponse
        from koa.features.generate_ontology_bootstrap.schemas import GenerateOntologyBootstrapJobResponse

        store = get_artifact_store()

        data = store.load_by_job_id(request.onboarding_job_id)
        if data is not None:
            onboarding_resp = OnboardingJobResponse.model_validate(data)
        else:
            onboarding_path = ARTIFACTS_DIR / "execute_onboarding" / request.onboarding_job_id / "job.json"
            if not onboarding_path.exists():
                raise ValueError(f"Onboarding job '{request.onboarding_job_id}' not found.")
            onboarding_resp = OnboardingJobResponse.model_validate(read_json(onboarding_path, {}))

        data = store.load_by_job_id(request.ontology_bootstrap_job_id)
        if data is not None:
            bootstrap_resp = GenerateOntologyBootstrapJobResponse.model_validate(data)
        else:
            bootstrap_path = ARTIFACTS_DIR / "generate_ontology_bootstrap" / request.ontology_bootstrap_job_id / "job.json"
            if not bootstrap_path.exists():
                raise ValueError(f"Bootstrap job '{request.ontology_bootstrap_job_id}' not found.")
            bootstrap_resp = GenerateOntologyBootstrapJobResponse.model_validate(read_json(bootstrap_path, {}))

        box = PipelineBox()
        box.set_artifact("execute_onboarding.response", onboarding_resp)
        box.set_artifact("generate_ontology_bootstrap.response", bootstrap_resp)
        box.set_ref("onboarding_job_id", request.onboarding_job_id)
        box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
        box.bootstrap_options.base_ontology_id = request.base_ontology_id
        self.execute(box)
        response = box.get_artifact("generate_ufo_projection.response")
        if not isinstance(response, GenerateUfoProjectionJobResponse):
            raise ValueError("Job did not produce a GenerateUfoProjectionJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateUfoProjectionJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateUfoProjectionJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateUfoProjectionJobResponse.model_validate(read_json(path, {}))
