from __future__ import annotations

from functools import lru_cache

from app.features.answer_enhancer.service import AnswerEnhancerService
from app.features.domain_policy.service import DomainPolicyService
from app.features.formal_ontology.service import FormalOntologyService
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
    from app.workflows.jobs.execute_onboarding_job import ExecuteOnboardingJob
    return ExecuteOnboardingJob(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


def get_generate_ontology_bootstrap_job():
    from app.workflows.jobs.generate_ontology_bootstrap_job import GenerateOntologyBootstrapJob
    return GenerateOntologyBootstrapJob(
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_generate_ufo_projection_job():
    from app.workflows.jobs.generate_ufo_projection_job import GenerateUfoProjectionJob
    return GenerateUfoProjectionJob(
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_extract_semantic_requirements_job():
    from app.workflows.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob
    return ExtractSemanticRequirementsJob(
        user_information_needs_service=get_user_information_needs_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_generate_semantic_bridge_job():
    from app.workflows.jobs.generate_semantic_bridge_job import GenerateSemanticBridgeJob
    return GenerateSemanticBridgeJob()


def get_generate_knowledge_base_job():
    from app.workflows.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob
    return GenerateKnowledgeBaseJob()


def get_generate_semantic_ground_job():
    from app.workflows.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob
    return GenerateSemanticGroundJob(
        user_information_needs_service=get_user_information_needs_service(),
        domain_policy_service=get_domain_policy_service(),
    )


def get_v2_answer_pipeline_service() -> V2AnswerPipelineService:
    from app.features.generate_answers.service import GenerateAnswersService
    from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
    from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
    from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService

    extract_svc = ExtractSemanticRequirementsService()
    bridge_svc = GenerateSemanticBridgeService()
    competency_svc = GenerateCompetencyQuestionsService(
        knowledge_base_service=get_knowledge_base_service(),
        extract_semantic_requirements_service=extract_svc,
    )
    answers_svc = GenerateAnswersService(
        knowledge_base_service=get_knowledge_base_service(),
        competency_questions_service=competency_svc,
        user_information_needs_service=get_user_information_needs_service(),
        generate_semantic_bridge_service=bridge_svc,
        answer_enhancer_service=get_answer_enhancer_service(),
        generate_semantic_ground_service=None,  # type: ignore[arg-type]
        execute_onboarding_service=None,  # type: ignore[arg-type]
    )
    return V2AnswerPipelineService(
        generate_competency_questions_service=competency_svc,
        generate_answers_service=answers_svc,
        user_information_needs_service=get_user_information_needs_service(),
        domain_policy_service=get_domain_policy_service(),
    )


# ---------------------------------------------------------------------------
# Domain feature service singletons (without start_job — that lives on jobs)
# ---------------------------------------------------------------------------

@lru_cache
def get_extract_semantic_requirements_service():
    from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
    return ExtractSemanticRequirementsService()


@lru_cache
def get_generate_semantic_bridge_service():
    from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
    return GenerateSemanticBridgeService()


@lru_cache
def get_generate_semantic_ground_service():
    from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
    return GenerateSemanticGroundService(domain_policy_service=get_domain_policy_service())


@lru_cache
def get_execute_onboarding_service():
    from app.features.execute_onboarding.service import ExecuteOnboardingService
    return ExecuteOnboardingService(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


@lru_cache
def get_extract_user_intent_service():
    from app.features.extract_user_intent.service import ExtractUserIntentService
    return ExtractUserIntentService(
        user_information_needs_service=get_user_information_needs_service(),
    )


@lru_cache
def get_generate_decision_logic_service():
    from app.features.generate_decision_logic.service import GenerateDecisionLogicService
    return GenerateDecisionLogicService(
        user_information_needs_service=get_user_information_needs_service(),
        extract_user_intent_service=get_extract_user_intent_service(),
        formal_ontology_service=get_formal_ontology_service(),
        domain_policy_service=get_domain_policy_service(),
    )


@lru_cache
def get_analyze_data_sources_service():
    from app.features.analyze_data_sources.service import AnalyzeDataSourcesService
    return AnalyzeDataSourcesService(
        user_information_needs_service=get_user_information_needs_service(),
        multiple_data_sources_service=get_multiple_data_sources_service(),
        extract_user_intent_service=get_extract_user_intent_service(),
        generate_decision_logic_service=get_generate_decision_logic_service(),
        formal_ontology_service=get_formal_ontology_service(),
        domain_policy_service=get_domain_policy_service(),
    )


@lru_cache
def get_generate_competency_questions_service():
    from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
    return GenerateCompetencyQuestionsService(
        knowledge_base_service=get_knowledge_base_service(),
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
    )


@lru_cache
def get_generate_answers_service():
    from app.features.generate_answers.service import GenerateAnswersService
    return GenerateAnswersService(
        knowledge_base_service=get_knowledge_base_service(),
        competency_questions_service=get_generate_competency_questions_service(),
        user_information_needs_service=get_user_information_needs_service(),
        generate_semantic_bridge_service=get_generate_semantic_bridge_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        execute_onboarding_service=get_execute_onboarding_service(),
    )


@lru_cache
def get_generate_decision_list_service():
    from app.features.generate_decision_list.service import GenerateDecisionListService
    return GenerateDecisionListService(
        user_information_needs_service=get_user_information_needs_service(),
        generate_answers_service=get_generate_answers_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        generate_decision_logic_service=get_generate_decision_logic_service(),
        analyze_data_sources_service=get_analyze_data_sources_service(),
        domain_policy_service=get_domain_policy_service(),
    )


@lru_cache
def get_generate_decision_explanations_service():
    from app.features.generate_decision_explanations.service import GenerateDecisionExplanationsService
    return GenerateDecisionExplanationsService(
        generate_decision_list_service=get_generate_decision_list_service(),
        generate_answers_service=get_generate_answers_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
    )


@lru_cache
def get_generate_decision_consistency_service():
    from app.features.generate_decision_consistency.service import GenerateDecisionConsistencyService
    return GenerateDecisionConsistencyService(
        extract_user_intent_service=get_extract_user_intent_service(),
        generate_decision_list_service=get_generate_decision_list_service(),
        generate_decision_explanations_service=get_generate_decision_explanations_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
    )


@lru_cache
def get_epistemic_clarification_cycle_service():
    from app.features.epistemic_clarification_cycle.service import EpistemicClarificationCycleService
    return EpistemicClarificationCycleService(
        user_information_needs_service=get_user_information_needs_service(),
        extract_semantic_requirements_service=get_extract_semantic_requirements_service(),
        generate_semantic_ground_service=get_generate_semantic_ground_service(),
        domain_policy_service=get_domain_policy_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
    )


# ---------------------------------------------------------------------------
# Job factories — own start_job/execute/get_job orchestration
# ---------------------------------------------------------------------------

def get_extract_user_intent_job():
    from app.workflows.jobs.extract_user_intent_job import ExtractUserIntentJob
    return ExtractUserIntentJob(service=get_extract_user_intent_service())


def get_generate_decision_logic_job():
    from app.workflows.jobs.generate_decision_logic_job import GenerateDecisionLogicJob
    return GenerateDecisionLogicJob(service=get_generate_decision_logic_service())


def get_analyze_data_sources_job():
    from app.workflows.jobs.analyze_data_sources_job import AnalyzeDataSourcesJob
    return AnalyzeDataSourcesJob(service=get_analyze_data_sources_service())


def get_generate_competency_questions_job():
    from app.workflows.jobs.generate_competency_questions_job import GenerateCompetencyQuestionsJob
    return GenerateCompetencyQuestionsJob(service=get_generate_competency_questions_service())


def get_generate_answers_job():
    from app.workflows.jobs.generate_answers_job import GenerateAnswersJob
    return GenerateAnswersJob(service=get_generate_answers_service())


def get_generate_decision_list_job():
    from app.workflows.jobs.generate_decision_list_job import GenerateDecisionListJob
    return GenerateDecisionListJob(service=get_generate_decision_list_service())


def get_generate_decision_explanations_job():
    from app.workflows.jobs.generate_decision_explanations_job import GenerateDecisionExplanationsJob
    return GenerateDecisionExplanationsJob(service=get_generate_decision_explanations_service())


def get_generate_decision_consistency_job():
    from app.workflows.jobs.generate_decision_consistency_job import GenerateDecisionConsistencyJob
    return GenerateDecisionConsistencyJob(service=get_generate_decision_consistency_service())


def get_epistemic_clarification_cycle_job():
    from app.workflows.jobs.epistemic_clarification_cycle_job import EpistemicClarificationCycleJob
    return EpistemicClarificationCycleJob(service=get_epistemic_clarification_cycle_service())


# ---------------------------------------------------------------------------
# Aggregated jobs that wrap raw services from existing job factories
# ---------------------------------------------------------------------------

def get_extract_semantic_requirements_job_for_pipeline():
    from app.workflows.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob
    return ExtractSemanticRequirementsJob(
        user_information_needs_service=get_user_information_needs_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def get_generate_semantic_bridge_job_for_pipeline():
    from app.workflows.jobs.generate_semantic_bridge_job import GenerateSemanticBridgeJob
    return GenerateSemanticBridgeJob()


def get_generate_knowledge_base_job_for_pipeline():
    from app.workflows.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob
    return GenerateKnowledgeBaseJob()


def get_generate_semantic_ground_job_for_pipeline():
    from app.workflows.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob
    return GenerateSemanticGroundJob(
        user_information_needs_service=get_user_information_needs_service(),
        domain_policy_service=get_domain_policy_service(),
    )


# ---------------------------------------------------------------------------
# KOA full pipeline service — runs all 17 stages end-to-end
# ---------------------------------------------------------------------------

@lru_cache
def get_koa_run_store():
    from app.workflows.orchestration.koa_full_pipeline import get_koa_run_store as _store
    return _store()


def get_koa_full_pipeline_service():
    from app.workflows.orchestration.koa_full_pipeline import KoaFullPipelineService
    return KoaFullPipelineService(
        store=get_koa_run_store(),
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
        formal_ontology_service=get_formal_ontology_service(),
        domain_policy_service=get_domain_policy_service(),
        knowledge_base_service=get_knowledge_base_service(),
        execute_onboarding_service=get_execute_onboarding_service(),
        extract_user_intent_job=get_extract_user_intent_job(),
        generate_decision_logic_job=get_generate_decision_logic_job(),
        analyze_data_sources_job=get_analyze_data_sources_job(),
        extract_semantic_requirements_job=get_extract_semantic_requirements_job_for_pipeline(),
        generate_semantic_bridge_job=get_generate_semantic_bridge_job_for_pipeline(),
        generate_knowledge_base_job=get_generate_knowledge_base_job_for_pipeline(),
        generate_semantic_ground_job=get_generate_semantic_ground_job_for_pipeline(),
        epistemic_clarification_cycle_job=get_epistemic_clarification_cycle_job(),
        generate_competency_questions_job=get_generate_competency_questions_job(),
        generate_answers_job=get_generate_answers_job(),
        generate_decision_list_job=get_generate_decision_list_job(),
        generate_decision_explanations_job=get_generate_decision_explanations_job(),
        generate_decision_consistency_job=get_generate_decision_consistency_job(),
    )
