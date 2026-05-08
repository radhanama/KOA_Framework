"""Initial knowledge base adapters behind a stable interface."""

from app.features.knowledge_base.knowledge_base_adapters.base import KnowledgeBaseAdapter
from app.features.knowledge_base.knowledge_base_adapters.onboarding_adapter import (
    OnboardingKnowledgeBaseAdapter,
)
from app.features.knowledge_base.knowledge_base_adapters.semantic_bridge_adapter import (
    SemanticBridgeKnowledgeBaseAdapter,
)

__all__ = [
    "KnowledgeBaseAdapter",
    "OnboardingKnowledgeBaseAdapter",
    "SemanticBridgeKnowledgeBaseAdapter",
]
