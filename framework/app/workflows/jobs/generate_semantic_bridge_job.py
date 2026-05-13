from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_semantic_bridge.criteria_model_builder import CriteriaModelBuilder
from app.features.generate_semantic_bridge.exporters.json_exporter import export_semantic_bridge_json
from app.features.generate_semantic_bridge.schemas import (
    SemanticBridgeJobResponse,
    SemanticBridgeRequest,
)
from app.features.generate_semantic_bridge.semantic_rules_builder import SemanticRulesBuilder
from app.features.generate_semantic_bridge.validator import validate_semantic_bridge_payload
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateSemanticBridgeJob(PipelineJob):
    def __init__(self) -> None:
        super().__init__("generate_semantic_bridge")
        self.criteria_builder = CriteriaModelBuilder()
        self.rules_builder = SemanticRulesBuilder()
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_bridge")

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.get_ref("semantic_requirements_job_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        extraction_job = box.get_artifact("extract_semantic_requirements.response")
        if extraction_job is None:
            raise ValueError("extract_semantic_requirements.response not found in box.")

        requirements_payload = read_json(Path(extraction_job.semantic_requirements_path), default={})
        concepts = requirements_payload.get("concepts", [])
        entities = requirements_payload.get("entities", [])
        relations = requirements_payload.get("relations", [])
        conditions = requirements_payload.get("conditions", [])
        question_frames = requirements_payload.get("question_frames", [])

        criteria = self.criteria_builder.build(
            question_frames=question_frames,
            concepts=concepts,
            entities=entities,
            relations=relations,
            conditions=conditions,
        )
        signatures, mappings, bridge_conditions = self.rules_builder.build(
            criteria=criteria,
            concepts=concepts,
            entities=entities,
            relations=relations,
            conditions=conditions,
            question_frames=question_frames,
        )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        semantic_bridge_path = job_dir / "semantic_bridge.json"

        generic_notes = [
            "O bridge e gerado a partir dos requisitos semanticos enriquecidos por user need, ontologia, bootstrap e projecao UFO.",
        ]
        bndes_specific_notes = [
            "Hotspots BNDES entram como vocabulario de dominio e fallback, nao como prova conclusiva.",
        ]
        heuristic_notes = [
            "As assinaturas ainda usam aliases e termos auxiliares, mas cada criterio preserva seus conceitos e condicoes alvo explicitamente.",
        ]

        semantic_requirements_job_id = str(box.get_ref("semantic_requirements_job_id", ""))
        payload_dict = {
            "job_id": job_id,
            "semantic_requirements_job_id": semantic_requirements_job_id,
            "criteria": [criterion.model_dump(mode="json") for criterion in criteria],
            "signatures": [signature.model_dump(mode="json") for signature in signatures],
            "mappings": [mapping.model_dump(mode="json") for mapping in mappings],
            "conditions": [condition.model_dump(mode="json") for condition in bridge_conditions],
            "generic_notes": generic_notes,
            "bndes_specific_notes": bndes_specific_notes,
            "heuristic_notes": heuristic_notes,
        }
        errors = validate_semantic_bridge_payload(payload_dict)
        if errors:
            raise ValueError("; ".join(errors))

        export_semantic_bridge_json(semantic_bridge_path, payload_dict)

        response = SemanticBridgeJobResponse(
            job_id=job_id,
            status="completed",
            semantic_requirements_job_id=semantic_requirements_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            semantic_bridge_path=str(semantic_bridge_path),
            criterion_count=len(criteria),
            signature_count=len(signatures),
            criteria=criteria,
            signatures=signatures,
            mappings=mappings,
            conditions=bridge_conditions,
            generic_notes=generic_notes,
            bndes_specific_notes=bndes_specific_notes,
            heuristic_notes=heuristic_notes,
        )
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

        return box

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: SemanticBridgeRequest) -> SemanticBridgeJobResponse:
        from app.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse

        store = get_artifact_store()
        data = store.load_by_job_id(request.semantic_requirements_job_id)
        if data is not None:
            sem_resp = SemanticRequirementsJobResponse.model_validate(data)
        else:
            sem_path = ARTIFACTS_DIR / "extract_semantic_requirements" / request.semantic_requirements_job_id / "job.json"
            if not sem_path.exists():
                raise ValueError(f"Semantic requirements job '{request.semantic_requirements_job_id}' not found.")
            sem_resp = SemanticRequirementsJobResponse.model_validate(read_json(sem_path, {}))
        box = PipelineBox()
        box.set_artifact("extract_semantic_requirements.response", sem_resp)
        box.set_ref("semantic_requirements_job_id", request.semantic_requirements_job_id)
        self.execute(box)
        response = box.get_artifact("generate_semantic_bridge.response")
        if not isinstance(response, SemanticBridgeJobResponse):
            raise ValueError("Job did not produce a SemanticBridgeJobResponse.")
        return response

    def get_job(self, job_id: str) -> SemanticBridgeJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return SemanticBridgeJobResponse.model_validate(data)
        for filename in ("semantic_bridge.json", "job.json"):
            path = self.jobs_dir / job_id / filename
            if path.exists():
                return SemanticBridgeJobResponse.model_validate(read_json(path, {}))
        return None
