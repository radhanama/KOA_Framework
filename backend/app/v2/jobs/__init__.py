"""Concrete v2 jobs."""

from app.v2.jobs.execute_onboarding_job import ExecuteOnboardingJob
from app.v2.jobs.extract_semantic_requirements_job import ExtractSemanticRequirementsJob
from app.v2.jobs.generate_answers_job import GenerateAnswersJob
from app.v2.jobs.generate_competency_questions_job import GenerateCompetencyQuestionsJob
from app.v2.jobs.generate_knowledge_base_job import GenerateKnowledgeBaseJob
from app.v2.jobs.generate_ontology_bootstrap_job import GenerateOntologyBootstrapJob
from app.v2.jobs.generate_semantic_ground_job import GenerateSemanticGroundJob
from app.v2.jobs.generate_semantic_bridge_job import GenerateSemanticBridgeJob
from app.v2.jobs.generate_ufo_projection_job import GenerateUfoProjectionJob

__all__ = [
    "ExecuteOnboardingJob",
    "ExtractSemanticRequirementsJob",
    "GenerateAnswersJob",
    "GenerateCompetencyQuestionsJob",
    "GenerateKnowledgeBaseJob",
    "GenerateOntologyBootstrapJob",
    "GenerateSemanticGroundJob",
    "GenerateSemanticBridgeJob",
    "GenerateUfoProjectionJob",
]
