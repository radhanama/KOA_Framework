import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.execute_onboarding.service import ExecuteOnboardingService
from app.extract_semantic_requirements.exporters.json_exporter import export_semantic_requirements_json
from app.extract_semantic_requirements.extractor import SemanticRequirementsExtractor
from app.extract_semantic_requirements.schemas import (
    SemanticRequirementsJobResponse,
    SemanticRequirementsRequest,
)
from app.extract_semantic_requirements.validator import validate_semantic_requirements_payload
from app.user_information_needs.service import UserInformationNeedsService


class ExtractSemanticRequirementsService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        execute_onboarding_service: ExecuteOnboardingService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.execute_onboarding_service = execute_onboarding_service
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
            "concepts": [concept.model_dump(mode="json") for concept in concepts],
            "entities": [entity.model_dump(mode="json") for entity in entities],
            "relations": [relation.model_dump(mode="json") for relation in relations],
            "conditions": [condition.model_dump(mode="json") for condition in conditions],
            "ambiguities": [ambiguity.model_dump(mode="json") for ambiguity in ambiguities],
            "question_frames": [question.model_dump(mode="json") for question in questions],
            "generic_notes": generic_notes,
            "bndes_specific_notes": bndes_specific_notes,
            "heuristic_notes": heuristic_notes,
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
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> SemanticRequirementsJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        if not job_file.exists():
            return None
        return SemanticRequirementsJobResponse.model_validate(read_json(job_file, default={}))
