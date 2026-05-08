from __future__ import annotations

from functools import lru_cache

from fastapi import HTTPException, status

from app.features.analyze_data_sources.service import AnalyzeDataSourcesService
from app.features.answer_enhancer.service import AnswerEnhancerService
from project.api.adapters import ServiceAdapterRegistry, configure_adapter_registry, get_adapter_registry
from app.features.domain_policy.service import DomainPolicyService
from app.features.epistemic_clarification_cycle.service import EpistemicClarificationCycleService
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.features.extract_user_intent.service import ExtractUserIntentService
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
from app.features.generate_decision_consistency.service import GenerateDecisionConsistencyService
from app.features.generate_decision_explanations.service import GenerateDecisionExplanationsService
from app.features.generate_decision_list.service import GenerateDecisionListService
from app.features.generate_decision_logic.service import GenerateDecisionLogicService
from app.features.generate_knowledge_base.service import GenerateKnowledgeBaseService
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.features.generate_ufo_projection.service import GenerateUfoProjectionService
from app.features.knowledge_base.service import KnowledgeBaseService
from app.features.multiple_data_sources.service import MultipleDataSourcesService
from app.features.multiple_data_sources.source_registry import SourceRegistry
from app.features.user_information_needs.service import UserInformationNeedsService
from app.features.user_information_needs.storage import InMemoryUserInformationNeedsStorage
from app.workflows.orchestration import (
    V2AnswerPipelineService,
    V2FormalPipelineService,
    V2GovernedOnboardingPipelineService,
    V2OnboardingBootstrapPipelineService,
    V2OnboardingPipelineService,
    V2SemanticPipelineService,
)


@lru_cache
def get_user_information_needs_storage() -> InMemoryUserInformationNeedsStorage:
    return InMemoryUserInformationNeedsStorage()


def get_user_information_needs_service() -> UserInformationNeedsService:
    return UserInformationNeedsService(storage=get_user_information_needs_storage())


@lru_cache
def get_source_registry() -> SourceRegistry:
    return SourceRegistry()


def get_multiple_data_sources_service() -> MultipleDataSourcesService:
    return MultipleDataSourcesService(registry=get_source_registry())


@lru_cache
def get_formal_ontology_service() -> FormalOntologyService:
    return FormalOntologyService()


@lru_cache
def get_domain_policy_service() -> DomainPolicyService:
    return DomainPolicyService()


@lru_cache
def get_answer_enhancer_service() -> AnswerEnhancerService:
    return AnswerEnhancerService()


def get_execute_onboarding_service() -> ExecuteOnboardingService:
    return ExecuteOnboardingService(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


def get_extract_semantic_requirements_service() -> ExtractSemanticRequirementsService:
    return ExtractSemanticRequirementsService(
        user_information_needs_service=get_user_information_needs_service(),
        execute_onboarding_service=get_execute_onboarding_service(),
        formal_ontology_service=get_formal_ontology_service(),
        generate_ontology_bootstrap_service=get_generate_ontology_bootstrap_service(),
        generate_ufo_projection_service=get_generate_ufo_projection_service(),
    )


def get_extract_user_intent_service() -> ExtractUserIntentService:
    return ExtractUserIntentService(
        user_information_needs_service=get_user_information_needs_service(),
    )


def get_generate_decision_logic_service() -> GenerateDecisionLogicService:
    return GenerateDecisionLogicService(
        user_information_needs_service=get_user_information_needs_service(),
        extract_user_intent_service=get_extract_user_intent_service(),
        formal_ontology_service=get_formal_ontology_service(),
        domain_policy_service=get_domain_policy_service(),
    )


def get_analyze_data_sources_service() -> AnalyzeDataSourcesService:
    return AnalyzeDataSourcesService(
        user_information_needs_service=get_user_information_needs_service(),
        multiple_data_sources_service=get_multiple_data_sources_service(),
        extract_user_intent_service=get_extract_user_intent_service(),
        generate_decision_logic_service=get_generate_decision_logic_service(),
        formal_ontology_service=get_formal_ontology_service(),
        domain_policy_service=get_domain_policy_service(),
    )


def get_generate_semantic_bridge_service() -> GenerateSemanticBridgeService:
    return GenerateSemanticBridgeService(
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
    )


def get_generate_ontology_bootstrap_service() -> GenerateOntologyBootstrapService:
    return GenerateOntologyBootstrapService(
        execute_onboarding_service=get_execute_onboarding_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_generate_knowledge_base_service() -> GenerateKnowledgeBaseService:
    return GenerateKnowledgeBaseService(
        execute_onboarding_service=get_execute_onboarding_service(),
        generate_semantic_bridge_service=get_generate_semantic_bridge_service(),
    )


@lru_cache
def get_knowledge_base_service() -> KnowledgeBaseService:
    return KnowledgeBaseService()


def get_generate_competency_questions_service() -> GenerateCompetencyQuestionsService:
    return GenerateCompetencyQuestionsService(
        knowledge_base_service=get_knowledge_base_service(),
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
    )


def get_generate_ufo_projection_service() -> GenerateUfoProjectionService:
    return GenerateUfoProjectionService(
        execute_onboarding_service=get_execute_onboarding_service(),
        generate_ontology_bootstrap_service=get_generate_ontology_bootstrap_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_generate_semantic_ground_service() -> GenerateSemanticGroundService:
    return GenerateSemanticGroundService(
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
        generate_semantic_bridge_service=get_generate_semantic_bridge_service(),
        knowledge_base_service=get_knowledge_base_service(),
        generate_ontology_bootstrap_service=get_generate_ontology_bootstrap_service(),
        generate_ufo_projection_service=get_generate_ufo_projection_service(),
        user_information_needs_service=get_user_information_needs_service(),
        domain_policy_service=get_domain_policy_service(),
    )


def get_generate_answers_service() -> GenerateAnswersService:
    return GenerateAnswersService(
        knowledge_base_service=get_knowledge_base_service(),
        competency_questions_service=get_generate_competency_questions_service(),
        user_information_needs_service=get_user_information_needs_service(),
        generate_semantic_bridge_service=get_generate_semantic_bridge_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        execute_onboarding_service=get_execute_onboarding_service(),
    )


def get_generate_decision_list_service() -> GenerateDecisionListService:
    return GenerateDecisionListService(
        user_information_needs_service=get_user_information_needs_service(),
        generate_answers_service=get_generate_answers_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        generate_decision_logic_service=get_generate_decision_logic_service(),
        analyze_data_sources_service=get_analyze_data_sources_service(),
        domain_policy_service=get_domain_policy_service(),
    )


def get_generate_decision_explanations_service() -> GenerateDecisionExplanationsService:
    return GenerateDecisionExplanationsService(
        generate_decision_list_service=get_generate_decision_list_service(),
        generate_answers_service=get_generate_answers_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
    )


def get_generate_decision_consistency_service() -> GenerateDecisionConsistencyService:
    return GenerateDecisionConsistencyService(
        extract_user_intent_service=get_extract_user_intent_service(),
        generate_decision_list_service=get_generate_decision_list_service(),
        generate_decision_explanations_service=get_generate_decision_explanations_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
    )


def get_epistemic_clarification_cycle_service() -> EpistemicClarificationCycleService:
    return EpistemicClarificationCycleService(
        user_information_needs_service=get_user_information_needs_service(),
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        domain_policy_service=get_domain_policy_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


@lru_cache
def configure_native_service_adapters() -> ServiceAdapterRegistry:
    return configure_adapter_registry(
        execute_onboarding_service=get_execute_onboarding_service(),
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
        generate_answers_service=get_generate_answers_service(),
        generate_competency_questions_service=get_generate_competency_questions_service(),
        generate_knowledge_base_service=get_generate_knowledge_base_service(),
        generate_ontology_bootstrap_service=get_generate_ontology_bootstrap_service(),
        generate_semantic_bridge_service=get_generate_semantic_bridge_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        generate_ufo_projection_service=get_generate_ufo_projection_service(),
    )


def _require_service(registry: ServiceAdapterRegistry, attribute: str):
    service = getattr(registry, attribute)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                f"The v2 adapter '{attribute}' is not configured yet. "
                "Configure the service adapters before using this route."
            ),
        )
    return service


def get_v2_onboarding_pipeline_service() -> V2OnboardingPipelineService:
    registry = get_adapter_registry()
    return V2OnboardingPipelineService(
        execute_onboarding_service=_require_service(registry, "execute_onboarding_service"),
    )


def get_v2_onboarding_bootstrap_pipeline_service() -> V2OnboardingBootstrapPipelineService:
    registry = get_adapter_registry()
    return V2OnboardingBootstrapPipelineService(
        execute_onboarding_service=_require_service(registry, "execute_onboarding_service"),
        generate_ontology_bootstrap_service=_require_service(
            registry, "generate_ontology_bootstrap_service"
        ),
    )


def get_v2_governed_onboarding_pipeline_service() -> V2GovernedOnboardingPipelineService:
    registry = get_adapter_registry()
    return V2GovernedOnboardingPipelineService(
        execute_onboarding_service=_require_service(registry, "execute_onboarding_service"),
        generate_ontology_bootstrap_service=_require_service(
            registry, "generate_ontology_bootstrap_service"
        ),
    )


def get_v2_formal_pipeline_service() -> V2FormalPipelineService:
    registry = get_adapter_registry()
    return V2FormalPipelineService(
        generate_ufo_projection_service=_require_service(registry, "generate_ufo_projection_service"),
    )


def get_v2_semantic_pipeline_service() -> V2SemanticPipelineService:
    registry = get_adapter_registry()
    return V2SemanticPipelineService(
        extract_semantic_requirements_service=_require_service(
            registry, "extract_semantic_requirements_service"
        ),
        generate_semantic_bridge_service=_require_service(
            registry, "generate_semantic_bridge_service"
        ),
        generate_knowledge_base_service=_require_service(
            registry, "generate_knowledge_base_service"
        ),
    )


def get_v2_answer_pipeline_service() -> V2AnswerPipelineService:
    registry = get_adapter_registry()
    return V2AnswerPipelineService(
        generate_competency_questions_service=_require_service(
            registry, "generate_competency_questions_service"
        ),
        generate_semantic_ground_service=_require_service(
            registry, "generate_semantic_ground_service"
        ),
        generate_answers_service=_require_service(registry, "generate_answers_service"),
    )
