from __future__ import annotations

from dataclasses import dataclass

from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_competency_questions.service import GenerateCompetencyQuestionsService
from app.features.generate_knowledge_base.service import GenerateKnowledgeBaseService
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.features.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.features.generate_ufo_projection.service import GenerateUfoProjectionService


@dataclass
class ServiceAdapterRegistry:
    execute_onboarding_service: ExecuteOnboardingService | None = None
    extract_semantic_requirements_service: ExtractSemanticRequirementsService | None = None
    generate_answers_service: GenerateAnswersService | None = None
    generate_competency_questions_service: GenerateCompetencyQuestionsService | None = None
    generate_knowledge_base_service: GenerateKnowledgeBaseService | None = None
    generate_ontology_bootstrap_service: GenerateOntologyBootstrapService | None = None
    generate_semantic_bridge_service: GenerateSemanticBridgeService | None = None
    generate_semantic_ground_service: GenerateSemanticGroundService | None = None
    generate_ufo_projection_service: GenerateUfoProjectionService | None = None


_REGISTRY = ServiceAdapterRegistry()


def get_adapter_registry() -> ServiceAdapterRegistry:
    return _REGISTRY


def configure_adapter_registry(**services) -> ServiceAdapterRegistry:
    registry = get_adapter_registry()
    for name, service in services.items():
        if not hasattr(registry, name):
            raise ValueError(f"Unknown adapter name '{name}'.")
        setattr(registry, name, service)
    return registry
