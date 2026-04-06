"""
KOA Framework - Pipelines Module

Pipelines pré-configurados para diferentes fluxos de trabalho do KOA Framework.

Pipelines Disponíveis:
    - CompleteOnboardingPipeline: Pipeline completo (Notebooks 1-6)
"""

from koa_framework.pipelines.complete_onboarding_pipeline import (
    CompleteOnboardingPipeline,
    OnboardingResult,
    create_pipeline
)

__all__ = [
    'CompleteOnboardingPipeline',
    'OnboardingResult',
    'create_pipeline'
]
