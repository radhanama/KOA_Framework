from __future__ import annotations

from app.features.analyze_data_sources.schemas import (
    DataSourceRequirementArtifact,
    GenerateDataSourceAnalysisJobResponse,
)
from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.extract_user_intent.service import ExtractUserIntentService
from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_decision_logic.service import GenerateDecisionLogicService
from app.features.multiple_data_sources.service import MultipleDataSourcesService
from app.features.user_information_needs.service import UserInformationNeedsService


class AnalyzeDataSourcesService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        multiple_data_sources_service: MultipleDataSourcesService,
        extract_user_intent_service: ExtractUserIntentService,
        generate_decision_logic_service: GenerateDecisionLogicService,
        formal_ontology_service: FormalOntologyService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.multiple_data_sources_service = multiple_data_sources_service
        self.extract_user_intent_service = extract_user_intent_service
        self.generate_decision_logic_service = generate_decision_logic_service
        self.formal_ontology_service = formal_ontology_service
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "analyze_data_sources")

    def get_job(self, job_id: str) -> GenerateDataSourceAnalysisJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDataSourceAnalysisJobResponse.model_validate(data)
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateDataSourceAnalysisJobResponse.model_validate(payload)

    def _build_requirement(
        self,
        *,
        requirement_id: str,
        label: str,
        status: str,
        coverage_tags: list[str],
        satisfied_by_source_keys: list[str],
        rationale: str,
        suggested_examples: list[str],
    ) -> DataSourceRequirementArtifact:
        return DataSourceRequirementArtifact(
            requirement_id=requirement_id,
            label=label,
            category="required",
            status=status,
            coverage_tags=coverage_tags,
            satisfied_by_source_keys=satisfied_by_source_keys,
            rationale=rationale,
            suggested_examples=suggested_examples,
        )
