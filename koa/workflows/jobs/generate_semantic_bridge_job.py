from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.generate_semantic_bridge.criteria_model_builder import CriteriaModelBuilder
from koa.features.generate_semantic_bridge.exporters.json_exporter import export_semantic_bridge_json
from koa.features.generate_semantic_bridge.schemas import (
    SemanticBridgeJobResponse,
    SemanticBridgeRequest,
)
from koa.features.generate_semantic_bridge.semantic_rules_builder import SemanticRulesBuilder
from koa.features.generate_semantic_bridge.validator import validate_semantic_bridge_payload
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateSemanticBridgeJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_semantic_bridge",
        label="Semantic bridge",
        summary="Reusable criteria, signatures, and semantic cues.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("generate_semantic_bridge")
        self.criteria_builder = CriteriaModelBuilder()
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_bridge")

    def _build_rules_builder(self, box: PipelineBox) -> SemanticRulesBuilder:
        """Build the rules builder with all case-specific data from the Box.

        Projects can populate:
          * ``bridge_heuristics``: tuple of ``BridgeHeuristic``
          * ``condition_term_map``: dict mapping ``predicate`` → terms
          * ``evidence_stopwords``: extra stopwords merged with framework defaults
          * ``excluded_entity_ids``: entity ids ignored as "formal targets"
        Empty by default keeps the framework domain-agnostic.
        """
        heuristics = box.artifacts.get("bridge_heuristics") or ()
        condition_term_map = box.artifacts.get("condition_term_map") or None
        evidence_stopwords = box.artifacts.get("evidence_stopwords") or None
        excluded_entity_ids = box.artifacts.get("excluded_entity_ids") or None
        return SemanticRulesBuilder(
            bridge_heuristics=tuple(heuristics),
            condition_term_map=dict(condition_term_map) if condition_term_map else None,
            extra_evidence_stopwords=(
                frozenset(evidence_stopwords) if evidence_stopwords else None
            ),
            excluded_entity_ids=(
                frozenset(excluded_entity_ids) if excluded_entity_ids else None
            ),
        )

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
        signatures, mappings, bridge_conditions = self._build_rules_builder(box).build(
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
        case_specific_notes = [
            "Hotspots de dominio (injetados pelo projeto) entram como vocabulario e fallback, nao como prova conclusiva.",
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
            "case_specific_notes": case_specific_notes,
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
            case_specific_notes=case_specific_notes,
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
        from koa.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse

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
