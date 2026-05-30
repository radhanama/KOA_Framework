"""Concrete v2 jobs."""

from app.workflows.jobs.analyze_data_sources_job import AnalyzeDataSourcesJob
from app.workflows.jobs.execute_onboarding_job import ExecuteOnboardingJob
from app.workflows.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob
from app.workflows.jobs.extract_user_intent_job import ExtractUserIntentJob
from app.workflows.jobs.generate_answers_job import GenerateAnswersJob
from app.workflows.jobs.generate_competency_questions_job import GenerateCompetencyQuestionsJob
from app.workflows.jobs.generate_decision_consistency_job import GenerateDecisionConsistencyJob
from app.workflows.jobs.generate_decision_explanations_job import GenerateDecisionExplanationsJob
from app.workflows.jobs.generate_decision_list_job import GenerateDecisionListJob
from app.workflows.jobs.generate_decision_logic_job import GenerateDecisionLogicJob
from app.workflows.jobs.generate_final_knowledge_base_job import GenerateFinalKnowledgeBaseJob
from app.workflows.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob
from app.workflows.jobs.generate_ontology_bootstrap_job import GenerateOntologyBootstrapJob
from app.workflows.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob
from app.workflows.jobs.generate_semantic_bridge_job import GenerateSemanticBridgeJob
from app.workflows.jobs.generate_ufo_projection_job import GenerateUfoProjectionJob

__all__ = [
    "AnalyzeDataSourcesJob",
    "ExecuteOnboardingJob",
    "ExtractSemanticRequirementsJob",
    "ExtractUserIntentJob",
    "GenerateAnswersJob",
    "GenerateCompetencyQuestionsJob",
    "GenerateDecisionConsistencyJob",
    "GenerateDecisionExplanationsJob",
    "GenerateDecisionListJob",
    "GenerateDecisionLogicJob",
    "GenerateFinalKnowledgeBaseJob",
    "GenerateKnowledgeBaseJob",
    "GenerateOntologyBootstrapJob",
    "GenerateSemanticGroundJob",
    "GenerateSemanticBridgeJob",
    "GenerateUfoProjectionJob",
]
