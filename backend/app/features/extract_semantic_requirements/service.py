import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.features.extract_semantic_requirements.exporters.json_exporter import export_semantic_requirements_json
from app.features.extract_semantic_requirements.extractor import SemanticRequirementsExtractor
from app.features.extract_semantic_requirements.schemas import (
    SemanticRequirementsJobResponse,
    SemanticRequirementsRequest,
)
from app.features.extract_semantic_requirements.validator import validate_semantic_requirements_payload
from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.features.generate_ufo_projection.service import GenerateUfoProjectionService
from app.features.user_information_needs.service import UserInformationNeedsService


class ExtractSemanticRequirementsService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        execute_onboarding_service: ExecuteOnboardingService,
        formal_ontology_service: FormalOntologyService | None = None,
        generate_ontology_bootstrap_service: GenerateOntologyBootstrapService | None = None,
        generate_ufo_projection_service: GenerateUfoProjectionService | None = None,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.execute_onboarding_service = execute_onboarding_service
        self.formal_ontology_service = formal_ontology_service
        self.generate_ontology_bootstrap_service = generate_ontology_bootstrap_service
        self.generate_ufo_projection_service = generate_ufo_projection_service
        self.extractor = SemanticRequirementsExtractor()
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_semantic_requirements")

    def start_job(self, payload: SemanticRequirementsRequest) -> SemanticRequirementsJobResponse:
        session = self.user_information_needs_service.get_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")
        internal_session = self.user_information_needs_service.get_internal_session(payload.session_id)

        onboarding_job = self.execute_onboarding_service.get_job(payload.onboarding_job_id)
        if onboarding_job is None:
            raise ValueError(f"Onboarding job '{payload.onboarding_job_id}' was not found.")

        contract_models = [
            json.loads(Path(contract.contract_model_path).read_text(encoding="utf-8"))
            for contract in onboarding_job.contracts
        ]
        formal_context = self._build_formal_context(payload, onboarding_job)

        (
            concepts,
            questions,
            entities,
            relations,
            conditions,
            ambiguities,
            generic_notes,
            bndes_specific_notes,
            heuristic_notes,
        ) = self.extractor.extract(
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

        artifact_payload = {
            "job_id": job_id,
            "session_id": payload.session_id,
            "onboarding_job_id": payload.onboarding_job_id,
            "base_ontology_id": payload.base_ontology_id,
            "ontology_bootstrap_job_id": payload.ontology_bootstrap_job_id,
            "ufo_projection_job_id": payload.ufo_projection_job_id,
            "concepts": [concept.model_dump(mode="json") for concept in concepts],
            "entities": [entity.model_dump(mode="json") for entity in entities],
            "relations": [relation.model_dump(mode="json") for relation in relations],
            "conditions": [condition.model_dump(mode="json") for condition in conditions],
            "ambiguities": [ambiguity.model_dump(mode="json") for ambiguity in ambiguities],
            "question_frames": [question.model_dump(mode="json") for question in questions],
            "generic_notes": generic_notes,
            "bndes_specific_notes": bndes_specific_notes,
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
            session_id=payload.session_id,
            onboarding_job_id=payload.onboarding_job_id,
            base_ontology_id=payload.base_ontology_id,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            ufo_projection_job_id=payload.ufo_projection_job_id,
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
            bndes_specific_notes=bndes_specific_notes,
            heuristic_notes=heuristic_notes,
            formal_context_summary=formal_context.get("summary", {}),
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> SemanticRequirementsJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        if not job_file.exists():
            return None
        return SemanticRequirementsJobResponse.model_validate(read_json(job_file, default={}))

    def _build_formal_context(
        self,
        payload: SemanticRequirementsRequest,
        onboarding_job,
    ) -> dict:
        base_ontology_id = payload.base_ontology_id or "ufo_service_contract_v2"
        context: dict = {
            "summary": {
                "base_ontology_id": base_ontology_id,
                "ontology_bootstrap_job_id": payload.ontology_bootstrap_job_id,
                "ufo_projection_job_id": payload.ufo_projection_job_id,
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

        if (
            self.generate_ontology_bootstrap_service is not None
            and payload.ontology_bootstrap_job_id
        ):
            bootstrap_job = self.generate_ontology_bootstrap_service.get_job(
                payload.ontology_bootstrap_job_id
            )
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

        if self.generate_ufo_projection_service is not None and payload.ufo_projection_job_id:
            ufo_job = self.generate_ufo_projection_service.get_job(payload.ufo_projection_job_id)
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
