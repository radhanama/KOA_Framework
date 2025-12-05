"""
Módulo de prompts para LLM.

Centraliza todos os prompts usados pelo framework.

Import prompts from prompt_templates for pipeline stages.
Import PromptManager for advanced template management.

See PROMPTS_ORGANIZATION.md for detailed documentation.
"""

from .prompt_manager import PromptManager
from .prompt_templates import (
    # Stage 1: Onboarding
    ONBOARDING_GENERATE_MODEL,
    
    # Stage 3: Bootstrap-Guided
    BOOTSTRAP_GUIDED_GENERATION,
    
    # Stage 5: Semantic Bridge
    SEMANTIC_BRIDGE_SYSTEM,
    SEMANTIC_BRIDGE_PROMPT,
    
    # Stage 6: Query Engine
    QUERY_KB_CONTEXT,
    QUERY_DECISION_PROMPT,
    
    # Refinement
    SEMANTIC_REFINEMENT_PROMPT,
    
    # Helper functions
    build_sample_knowledge_block,
    build_competency_questions_block,
    build_conversation_history_block,
)

__all__ = [
    'PromptManager',
    'ONBOARDING_GENERATE_MODEL',
    'BOOTSTRAP_GUIDED_GENERATION',
    'SEMANTIC_BRIDGE_SYSTEM',
    'SEMANTIC_BRIDGE_PROMPT',
    'QUERY_KB_CONTEXT',
    'QUERY_DECISION_PROMPT',
    'SEMANTIC_REFINEMENT_PROMPT',
    'build_sample_knowledge_block',
    'build_competency_questions_block',
    'build_conversation_history_block',
]
