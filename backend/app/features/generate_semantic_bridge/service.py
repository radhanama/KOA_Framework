from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_semantic_bridge.criteria_model_builder import CriteriaModelBuilder
from app.features.generate_semantic_bridge.exporters.json_exporter import export_semantic_bridge_json
from app.features.generate_semantic_bridge.schemas import (
    SemanticBridgeJobResponse,
    SemanticBridgeRequest,
)
from app.features.generate_semantic_bridge.semantic_rules_builder import SemanticRulesBuilder
from app.features.generate_semantic_bridge.validator import validate_semantic_bridge_payload


class GenerateSemanticBridgeService:
    def __init__(self, extract_semantic_requirements_service: ExtractSemanticRequirementsService) -> None:
        self.extract_semantic_requirements_service = extract_semantic_requirements_service
        self.criteria_builder = CriteriaModelBuilder()
        self.rules_builder = SemanticRulesBuilder()
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_bridge")

    def start_job(self, payload: SemanticBridgeRequest) -> SemanticBridgeJobResponse:
        extraction_job = self.extract_semantic_requirements_service.get_job(payload.semantic_requirements_job_id)
        if extraction_job is None:
            raise ValueError(
                f"Semantic requirements job '{payload.semantic_requirements_job_id}' was not found."
            )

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

        payload_dict = {
            "job_id": job_id,
            "semantic_requirements_job_id": payload.semantic_requirements_job_id,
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
            semantic_requirements_job_id=payload.semantic_requirements_job_id,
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
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> SemanticBridgeJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        if not job_file.exists():
            return None
        return SemanticBridgeJobResponse.model_validate(read_json(job_file, default={}))
