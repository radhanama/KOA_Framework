"""
KOA Framework - Contracts Instance

Domain-specific implementation for Brazilian public contracts analysis.

Modules:
- prompts: Custom prompts optimized for contract extraction
- run_pipeline: Main script to execute the complete pipeline
- config: Configuration for contracts domain

See README.md for usage instructions.
"""

from .prompts import (
    CONTRACTS_ONBOARDING_GENERATE,
    CONTRACTS_BOOTSTRAP_GUIDED,
    CONTRACTS_COMPETENCY_QUESTIONS,
    get_contracts_prompt,
)

__all__ = [
    'CONTRACTS_ONBOARDING_GENERATE',
    'CONTRACTS_BOOTSTRAP_GUIDED',
    'CONTRACTS_COMPETENCY_QUESTIONS',
    'get_contracts_prompt',
]
