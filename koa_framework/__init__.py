"""Interface pública do pacote koa_framework.

Expose as principais classes para uso como biblioteca.
"""

from .config import Settings, settings
from .ingestion.pdf_extractor import PdfToTextExtractor
from .onboarding.ontology_generation import OntologyGenerationAgent
from .onboarding.semantic_refinement import SemanticRefinementAgent
from .competency.questions import CompetencyQuestionsLoader
from .competency.enricher import CompetencyBasedEnricher
from .prolog.repository import PrologRepository
from .prolog.engine import PrologEngine
from .prolog.llm_assistant import LLMPrologQueryAssistant
from .query.intent_refinement import IntentRefinementLLM
from .query.hybrid_engine import HybridQueryEngine

# Graph database support (Neo4j)
from .graph import (
    Neo4jEngine,
    GraphQueryResult,
    SemanticGraphBuilder,
    SemanticRelation,
    SemanticQueryEngine,
    SemanticSearchResult,
)

__all__ = [
	"Settings",
	"settings",
	"PdfToTextExtractor",
	"OntologyGenerationAgent",
	"SemanticRefinementAgent",
	"CompetencyQuestionsLoader",
	"CompetencyBasedEnricher",
	"PrologRepository",
	"PrologEngine",
	"LLMPrologQueryAssistant",
	"IntentRefinementLLM",
	"HybridQueryEngine",
	# Graph module
	"Neo4jEngine",
	"GraphQueryResult",
	"SemanticGraphBuilder",
	"SemanticRelation",
	"SemanticQueryEngine",
	"SemanticSearchResult",
]
