from __future__ import annotations

from functools import lru_cache

from koa.features.answer_enhancer.service import AnswerEnhancerService
from koa.features.domain_policy.service import DomainPolicyService
from koa.features.formal_ontology.service import FormalOntologyService
from koa.features.knowledge_base.service import KnowledgeBaseService
from koa.features.multiple_data_sources.service import MultipleDataSourcesService
from koa.features.multiple_data_sources.source_registry import SourceRegistry
from koa.features.user_information_needs.service import UserInformationNeedsService
from koa.features.user_information_needs.storage import InMemoryUserInformationNeedsStorage
from koa.workflows.orchestration import (
    V2AnswerPipelineService,
    V2FormalPipelineService,
    V2GovernedOnboardingPipelineService,
    V2OnboardingBootstrapPipelineService,
    V2OnboardingPipelineService,
    V2SemanticPipelineService,
)


# ---------------------------------------------------------------------------
# Utility service singletons — shared across the whole process
# ---------------------------------------------------------------------------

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


@lru_cache
def get_knowledge_base_service() -> KnowledgeBaseService:
    return KnowledgeBaseService()


# ---------------------------------------------------------------------------
# Orchestration pipeline service factories (kept for API route compatibility)
# ---------------------------------------------------------------------------

def get_v2_onboarding_pipeline_service() -> V2OnboardingPipelineService:
    return V2OnboardingPipelineService(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


def get_v2_onboarding_bootstrap_pipeline_service() -> V2OnboardingBootstrapPipelineService:
    return V2OnboardingBootstrapPipelineService(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_v2_governed_onboarding_pipeline_service() -> V2GovernedOnboardingPipelineService:
    return V2GovernedOnboardingPipelineService(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_v2_formal_pipeline_service() -> V2FormalPipelineService:
    return V2FormalPipelineService(
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_v2_semantic_pipeline_service() -> V2SemanticPipelineService:
    return V2SemanticPipelineService(
        user_information_needs_service=get_user_information_needs_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


# ---------------------------------------------------------------------------
# Job singletons — direct execution, no service layer
# ---------------------------------------------------------------------------

def get_execute_onboarding_job():
    from koa.workflows.jobs.execute_onboarding_job import ExecuteOnboardingJob
    return ExecuteOnboardingJob()


def get_generate_ontology_bootstrap_job():
    from koa.workflows.jobs.generate_ontology_bootstrap_job import GenerateOntologyBootstrapJob
    return GenerateOntologyBootstrapJob()


def get_generate_ufo_projection_job():
    from koa.workflows.jobs.generate_ufo_projection_job import GenerateUfoProjectionJob
    return GenerateUfoProjectionJob()


def get_extract_semantic_requirements_job():
    from koa.workflows.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob
    return ExtractSemanticRequirementsJob()


def get_generate_semantic_bridge_job():
    from koa.workflows.jobs.generate_semantic_bridge_job import GenerateSemanticBridgeJob
    return GenerateSemanticBridgeJob()


def get_generate_knowledge_base_job():
    from koa.workflows.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob
    return GenerateKnowledgeBaseJob()


def get_generate_semantic_ground_job():
    from koa.workflows.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob
    return GenerateSemanticGroundJob()


def get_v2_answer_pipeline_service() -> V2AnswerPipelineService:
    return V2AnswerPipelineService()


# ---------------------------------------------------------------------------
# Domain feature service singletons (without start_job — that lives on jobs)
# ---------------------------------------------------------------------------

@lru_cache
def get_generate_knowledge_base_service():
    from koa.features.generate_knowledge_base.service import GenerateKnowledgeBaseService
    return GenerateKnowledgeBaseService()


@lru_cache
def get_extract_semantic_requirements_service():
    from koa.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
    return ExtractSemanticRequirementsService()


@lru_cache
def get_generate_semantic_bridge_service():
    from koa.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
    return GenerateSemanticBridgeService()


@lru_cache
def get_generate_semantic_ground_service():
    from koa.features.generate_semantic_ground.service import GenerateSemanticGroundService
    return GenerateSemanticGroundService(domain_policy_service=get_domain_policy_service())


@lru_cache
def get_execute_onboarding_service():
    from koa.features.execute_onboarding.service import ExecuteOnboardingService
    return ExecuteOnboardingService(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


def get_extract_user_intent_service():
    from koa.features.extract_user_intent import service
    return service


def get_generate_decision_logic_service():
    from koa.features.generate_decision_logic import service
    return service


def get_analyze_data_sources_service():
    from koa.features.analyze_data_sources import service
    return service


def get_generate_competency_questions_service():
    from koa.features.generate_competency_questions import service
    return service


def get_generate_answers_service():
    from koa.features.generate_answers import service
    return service


def get_generate_decision_list_service():
    from koa.features.generate_decision_list import service
    return service


def get_generate_decision_explanations_service():
    from koa.features.generate_decision_explanations import service
    return service


def get_generate_decision_consistency_service():
    from koa.features.generate_decision_consistency import service
    return service


def get_epistemic_clarification_cycle_service():
    from koa.features.epistemic_clarification_cycle import service
    return service


# ---------------------------------------------------------------------------
# Job factories — own start_job/execute/get_job orchestration
# ---------------------------------------------------------------------------

def get_extract_user_intent_job():
    from koa.workflows.jobs.extract_user_intent_job import ExtractUserIntentJob
    return ExtractUserIntentJob()


def get_generate_decision_logic_job():
    from koa.workflows.jobs.generate_decision_logic_job import GenerateDecisionLogicJob
    return GenerateDecisionLogicJob()


def get_analyze_data_sources_job():
    from koa.workflows.jobs.analyze_data_sources_job import AnalyzeDataSourcesJob
    return AnalyzeDataSourcesJob()


def get_generate_competency_questions_job():
    from koa.workflows.jobs.generate_competency_questions_job import GenerateCompetencyQuestionsJob
    return GenerateCompetencyQuestionsJob()


def get_generate_answers_job():
    from koa.workflows.jobs.generate_answers_job import GenerateAnswersJob
    return GenerateAnswersJob()


def get_generate_decision_list_job():
    from koa.workflows.jobs.generate_decision_list_job import GenerateDecisionListJob
    return GenerateDecisionListJob()


def get_generate_decision_explanations_job():
    from koa.workflows.jobs.generate_decision_explanations_job import GenerateDecisionExplanationsJob
    return GenerateDecisionExplanationsJob()


def get_generate_decision_consistency_job():
    from koa.workflows.jobs.generate_decision_consistency_job import GenerateDecisionConsistencyJob
    return GenerateDecisionConsistencyJob()


def get_epistemic_clarification_cycle_job():
    from koa.workflows.jobs.epistemic_clarification_cycle_job import EpistemicClarificationCycleJob
    return EpistemicClarificationCycleJob()


# ---------------------------------------------------------------------------
# KOA full pipeline service — runs all 17 stages end-to-end
# ---------------------------------------------------------------------------

@lru_cache
def get_koa_run_store():
    from koa.workflows.orchestration.koa_full_pipeline import get_koa_run_store as _store
    return _store()


def get_v2_koa_pipeline_service():
    from koa.workflows.orchestration.koa_pipeline import V2KoaPipelineService
    return V2KoaPipelineService()


@lru_cache
def get_koa_full_pipeline_service():
    from koa.workflows.orchestration.koa_full_pipeline import KoaFullPipelineService
    return KoaFullPipelineService()
