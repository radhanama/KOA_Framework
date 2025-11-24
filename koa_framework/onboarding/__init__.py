"""Agentes responsáveis pelo processo de onboarding do conhecimento."""

from .ontology_generation import OntologyGenerationAgent
from .semantic_refinement import SemanticRefinementAgent

__all__ = [
    "OntologyGenerationAgent",
    "SemanticRefinementAgent",
]
