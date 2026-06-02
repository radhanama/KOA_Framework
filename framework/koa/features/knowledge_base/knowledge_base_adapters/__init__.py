"""Initial knowledge base adapters behind a stable interface."""

from koa.features.knowledge_base.knowledge_base_adapters.base import KnowledgeBaseAdapter
from koa.features.knowledge_base.knowledge_base_adapters.onboarding_adapter import (
    OnboardingKnowledgeBaseAdapter,
)
from koa.features.knowledge_base.knowledge_base_adapters.semantic_bridge_adapter import (
    SemanticBridgeKnowledgeBaseAdapter,
)

__all__ = [
    "KnowledgeBaseAdapter",
    "OnboardingKnowledgeBaseAdapter",
    "SemanticBridgeKnowledgeBaseAdapter",
]
