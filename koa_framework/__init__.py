"""Interface pública do pacote koa_framework.

Expose as principais classes para uso como biblioteca.
"""

# Core configuration
from .config import Settings, settings

# Pipeline architecture (recommended)
from .pipeline import Box, Job, Pipeline

# Complete pipelines
from .pipelines import (
    CompleteOnboardingPipeline,
    OnboardingResult,
    create_pipeline
)

# Persistence layer
from .persistence.persister import Persister
from .persistence.prolog_persister import PrologPersister

# Individual jobs
from .pipeline.jobs.onboarding_job import OnboardingJob
from .pipeline.jobs.ontology_bootstrap_job import OntologyBootstrapJob
from .pipeline.jobs.bootstrap_guided_onboarding_job import BootstrapGuidedOnboardingJob
from .pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from .pipeline.jobs.semantic_bridge_job import SemanticBridgeJob
from .pipeline.jobs.query_engine_job import QueryEngineJob

# Direct usage classes
from .ingestion.pdf_extractor import PdfToTextExtractor
from .onboarding.ontology_generation import OntologyGenerationAgent
from .onboarding.semantic_refinement import SemanticRefinementAgent
from .prolog.repository import PrologRepository
from .prolog.engine import PrologEngine
from .prolog.llm_assistant import LLMPrologQueryAssistant
from .query.intent_refinement import IntentRefinementLLM
from .query.hybrid_engine import HybridQueryEngine, HybridEngine
from .query.clarification_engine import ClarificationEngine, ConversationalQueryEngine
from .competency.enricher import CompetencyBasedEnricher

__all__ = [
    # Configuration
    "Settings",
    "settings",
    
    # Pipeline (recommended usage)
    "Box",
    "Job",
    "Pipeline",
    "CompleteOnboardingPipeline",
    "OnboardingResult",
    "create_pipeline",
    
    # Individual jobs
    "OnboardingJob",
    "OntologyBootstrapJob",
    "BootstrapGuidedOnboardingJob",
    "SemanticUnpackingJob",
    "SemanticBridgeJob",
    "QueryEngineJob",
    
    # Persistence
    "Persister",
    "PrologPersister",
    
    # Query engines
    "HybridQueryEngine",
    "HybridEngine",
    "ClarificationEngine",
    "ConversationalQueryEngine",
    "IntentRefinementLLM",
    
    # Direct usage
    "PdfToTextExtractor",
    "OntologyGenerationAgent",
    "SemanticRefinementAgent",
    "PrologRepository",
    "PrologEngine",
    "LLMPrologQueryAssistant",

    # Competency enrichment (legacy public API)
    "CompetencyBasedEnricher",
]
