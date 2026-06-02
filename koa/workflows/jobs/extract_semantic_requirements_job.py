from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.extract_semantic_requirements.exporters.json_exporter import export_semantic_requirements_json
from koa.features.extract_semantic_requirements.extractor import SemanticRequirementsExtractor
from koa.features.extract_semantic_requirements.schemas import (
    SemanticRequirementsJobResponse,
    SemanticRequirementsRequest,
)
from koa.features.extract_semantic_requirements.validator import validate_semantic_requirements_payload
from koa.features.formal_ontology.service import FormalOntologyService
from koa.features.user_information_needs.service import UserInformationNeedsService
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class ExtractSemanticRequirementsJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="extract_semantic_requirements",
        label="Requirements",
        summary="Concepts and question frames extracted from the need and the contracts.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("extract_semantic_requirements")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_semantic_requirements")

    def _build_extractor(self, box: PipelineBox) -> SemanticRequirementsExtractor:
        """Build the extractor with case-specific heuristics from the Box.

        Projects populate ``box.artifacts['heuristic_concepts']`` with a tuple
        of ``HeuristicConcept`` before this job runs. When the artifact is
        missing the framework runs with no heuristics (purely generic).
        """
        heuristics = box.artifacts.get("heuristic_concepts") or ()
        return SemanticRequirementsExtractor(
            heuristic_concepts=tuple(heuristics),
            case_corpus_label=box.artifacts.get("case_corpus_label") or "Case corpus",
            case_customer_label=box.artifacts.get("case_customer_label"),
        )

    @property
    def user_information_needs_service(self) -> UserInformationNeedsService:
        from koa.factories import get_user_information_needs_service
        return get_user_information_needs_service()

    @property
    def formal_ontology_service(self) -> FormalOntologyService:
        from koa.factories import get_formal_ontology_service
        return get_formal_ontology_service()

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.session_id and box.get_ref("onboarding_job_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        session_id = box.session_id or ""
        session = self.user_information_needs_service.get_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")
        internal_session = self.user_information_needs_service.get_internal_session(session_id)

        onboarding_job = (
            box.get_artifact("execute_onboarding_governed.response")
            or box.get_artifact("execute_onboarding.response")
        )
        if onboarding_job is None:
            raise ValueError("No onboarding response found in box.")

        contract_models = [
            read_json(Path(contract.contract_model_path), default={})
            for contract in onboarding_job.contracts
        ]
        formal_context = self._build_formal_context(box, onboarding_job)

        (
            concepts,
            questions,
            entities,
            relations,
            conditions,
            ambiguities,
            generic_notes,
            case_specific_notes,
            heuristic_notes,
        ) = self._build_extractor(box).extract(
            session_text=session.user_information_needs,
            contract_models=contract_models,
            formal_context=formal_context,
            clarification_commitments=[
                item.model_dump(mode="json") for item in internal_session.clarification_commitments
            ]
            if internal_session is not None
            else [],
        )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        semantic_requirements_path = job_dir / "semantic_requirements.json"

        base_ontology_id = box.bootstrap_options.base_ontology_id
        ontology_bootstrap_job_id = (
            str(box.get_ref("ontology_bootstrap_job_id"))
            if box.get_ref("ontology_bootstrap_job_id")
            else None
        )
        ufo_projection_job_id = (
            str(box.get_ref("ufo_projection_job_id"))
            if box.get_ref("ufo_projection_job_id")
            else None
        )

        artifact_payload = {
            "job_id": job_id,
            "session_id": session_id,
            "onboarding_job_id": str(box.get_ref("onboarding_job_id", "")),
            "base_ontology_id": base_ontology_id,
            "ontology_bootstrap_job_id": ontology_bootstrap_job_id,
            "ufo_projection_job_id": ufo_projection_job_id,
            "concepts": [concept.model_dump(mode="json") for concept in concepts],
            "entities": [entity.model_dump(mode="json") for entity in entities],
            "relations": [relation.model_dump(mode="json") for relation in relations],
            "conditions": [condition.model_dump(mode="json") for condition in conditions],
            "ambiguities": [ambiguity.model_dump(mode="json") for ambiguity in ambiguities],
            "question_frames": [question.model_dump(mode="json") for question in questions],
            "generic_notes": generic_notes,
            "case_specific_notes": case_specific_notes,
            "heuristic_notes": heuristic_notes,
            "formal_context_summary": formal_context.get("summary", {}),
            "contracts": [contract["contract_id"] for contract in contract_models],
        }
        errors = validate_semantic_requirements_payload(artifact_payload)
        if errors:
            raise ValueError("; ".join(errors))

        export_semantic_requirements_json(semantic_requirements_path, artifact_payload)

        response = SemanticRequirementsJobResponse(
            job_id=job_id,
            status="completed",
            session_id=session_id,
            onboarding_job_id=str(box.get_ref("onboarding_job_id", "")),
            base_ontology_id=base_ontology_id,
            ontology_bootstrap_job_id=ontology_bootstrap_job_id,
            ufo_projection_job_id=ufo_projection_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            semantic_requirements_path=str(semantic_requirements_path),
            concept_count=len(concepts),
            question_count=len(questions),
            concepts=concepts,
            entities=entities,
            relations=relations,
            conditions=conditions,
            ambiguities=ambiguities,
            question_frames=questions,
            generic_notes=generic_notes,
            case_specific_notes=case_specific_notes,
            heuristic_notes=heuristic_notes,
            formal_context_summary=formal_context.get("summary", {}),
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="semantic_requirements_job_id",
        )
        box.set_artifact("extract_semantic_requirements.response", response)
        box.set_artifact("extract_semantic_requirements.job_id", response.job_id)
        box.set_artifact("extract_semantic_requirements.question_frames", response.question_frames)
        box.set_artifact("extract_semantic_requirements.artifact_directory", response.artifact_directory)
        return box

    def _build_formal_context(self, box: PipelineBox, onboarding_job) -> dict:
        # Case-agnostic: no UFO fallback. Cases that use a base ontology (BNDES)
        # set base_ontology_id explicitly; academic leaves it empty (skipped below).
        base_ontology_id = box.bootstrap_options.base_ontology_id
        context: dict = {
            "summary": {
                "base_ontology_id": base_ontology_id,
                "ontology_bootstrap_job_id": str(box.get_ref("ontology_bootstrap_job_id") or ""),
                "ufo_projection_job_id": str(box.get_ref("ufo_projection_job_id") or ""),
                "contract_prolog_count": 0,
                "has_base_ontology": False,
                "has_ontology_bootstrap": False,
                "has_ufo_projection": False,
            },
            "base_ontology": {},
            "ontology_bootstrap": {},
            "ufo_projection": {},
            "contract_prologs": [],
        }

        if self.formal_ontology_service is not None and base_ontology_id:
            base_ontology = self.formal_ontology_service.get_base_ontology(base_ontology_id)
            if base_ontology is not None:
                context["base_ontology"] = {
                    "record": base_ontology.record.model_dump(mode="json"),
                    "content": base_ontology.content,
                }
                context["summary"]["has_base_ontology"] = True

        bootstrap_job = box.get_artifact("generate_ontology_bootstrap.response")
        if bootstrap_job is not None:
            context["ontology_bootstrap"] = {
                "job_id": bootstrap_job.job_id,
                "base_ontology_id": bootstrap_job.base_ontology_id,
                "selected_gold_contract_ids": bootstrap_job.selected_gold_contract_ids,
                "summary": bootstrap_job.summary.model_dump(mode="json"),
                "frozen_tbox_predicates": bootstrap_job.frozen_tbox_predicates,
                "payload": bootstrap_job.ontology_bootstrap_payload,
                "prolog_content": bootstrap_job.ontology_bootstrap_prolog_content,
            }
            context["summary"]["has_ontology_bootstrap"] = True
            context["summary"]["selected_gold_contract_ids"] = bootstrap_job.selected_gold_contract_ids

        ufo_job = box.get_artifact("generate_ufo_projection.response")
        if ufo_job is not None:
            context["ufo_projection"] = {
                "job_id": ufo_job.job_id,
                "base_ontology_id": ufo_job.base_ontology_id,
                "entity_count": ufo_job.entity_count,
                "entity_type_breakdown": ufo_job.mapping_report.get("entity_type_breakdown", {}),
                "relation_type_breakdown": ufo_job.mapping_report.get("relation_type_breakdown", {}),
                "entities": [entity.model_dump(mode="json") for entity in ufo_job.entities[:250]],
                "relations": [relation.model_dump(mode="json") for relation in ufo_job.relations[:250]],
                "prolog_content": ufo_job.ufo_projection_prolog_content,
            }
            context["summary"]["has_ufo_projection"] = True
            context["summary"]["ufo_entity_count"] = ufo_job.entity_count

        contract_prologs: list[dict[str, str]] = []
        for contract in onboarding_job.contracts:
            if not contract.contract_prolog_path:
                continue
            path = Path(contract.contract_prolog_path)
            if not path.exists():
                continue
            contract_prologs.append(
                {
                    "contract_id": contract.contract_id,
                    "content": path.read_text(encoding="utf-8", errors="replace")[:16000],
                }
            )
        context["contract_prologs"] = contract_prologs
        context["summary"]["contract_prolog_count"] = len(contract_prologs)
        return context

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: "SemanticRequirementsRequest") -> "SemanticRequirementsJobResponse":
        from koa.core.io_utils import read_json
        from koa.features.execute_onboarding.schemas import OnboardingJobResponse
        from koa.features.generate_ontology_bootstrap.schemas import GenerateOntologyBootstrapJobResponse
        from koa.features.generate_ufo_projection.schemas import GenerateUfoProjectionJobResponse

        store = get_artifact_store()

        data = store.load_by_job_id(request.onboarding_job_id)
        if data is not None:
            onboarding_resp = OnboardingJobResponse.model_validate(data)
        else:
            onboarding_path = ARTIFACTS_DIR / "execute_onboarding" / request.onboarding_job_id / "job.json"
            if not onboarding_path.exists():
                raise ValueError(f"Onboarding job '{request.onboarding_job_id}' not found.")
            onboarding_resp = OnboardingJobResponse.model_validate(read_json(onboarding_path, {}))

        box = PipelineBox()
        box.session_id = request.session_id
        box.set_artifact("execute_onboarding.response", onboarding_resp)
        box.set_ref("onboarding_job_id", request.onboarding_job_id)

        if request.ontology_bootstrap_job_id:
            bp_data = store.load_by_job_id(request.ontology_bootstrap_job_id)
            if bp_data is not None:
                box.set_artifact("generate_ontology_bootstrap.response",
                                 GenerateOntologyBootstrapJobResponse.model_validate(bp_data))
                box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
            else:
                bp = ARTIFACTS_DIR / "generate_ontology_bootstrap" / request.ontology_bootstrap_job_id / "job.json"
                if bp.exists():
                    box.set_artifact(
                        "generate_ontology_bootstrap.response",
                        GenerateOntologyBootstrapJobResponse.model_validate(read_json(bp, {})),
                    )
                    box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)

        if request.ufo_projection_job_id:
            up_data = store.load_by_job_id(request.ufo_projection_job_id)
            if up_data is not None:
                box.set_artifact("generate_ufo_projection.response",
                                 GenerateUfoProjectionJobResponse.model_validate(up_data))
                box.set_ref("ufo_projection_job_id", request.ufo_projection_job_id)
            else:
                up = ARTIFACTS_DIR / "generate_ufo_projection" / request.ufo_projection_job_id / "job.json"
                if up.exists():
                    box.set_artifact(
                        "generate_ufo_projection.response",
                        GenerateUfoProjectionJobResponse.model_validate(read_json(up, {})),
                    )
                    box.set_ref("ufo_projection_job_id", request.ufo_projection_job_id)

        self.execute(box)
        response = box.get_artifact("extract_semantic_requirements.response")
        if not isinstance(response, SemanticRequirementsJobResponse):
            raise ValueError("Job did not produce a SemanticRequirementsJobResponse.")
        return response

    def get_job(self, job_id: str) -> SemanticRequirementsJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return SemanticRequirementsJobResponse.model_validate(data)
        for filename in ("semantic_requirements.json", "job.json"):
            path = self.jobs_dir / job_id / filename
            if path.exists():
                return SemanticRequirementsJobResponse.model_validate(read_json(path, {}))
        return None
