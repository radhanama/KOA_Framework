# UnifiedEnricher - Base class for unified enrichment
#
# This is now a generic base class. Domain-specific implementations
# should be created in instances/ directory.
# 
# For academic domain, see: KOA_Framework/instances/academic/unified_enricher.py

from koa_framework.config.koa_config import KOAConfig
from koa_framework.prompts.prompt_manager import PromptManager
import logging

logger = logging.getLogger(__name__)


class BaseUnifiedEnricher:
    """
    Base class for unified enrichment (Neo4j + Prolog + Competency Questions).
    
    Provides generic LLM-based discovery functions that can be used by
    domain-specific implementations.
    
    Domain-specific enrichers should extend this class and implement:
    - fetch_nodes_for_prolog()
    - fetch_nodes_for_semantic_graph()
    - generate_prolog_ontology()
    - build_semantic_graph()
    """
    def __init__(self, config: KOAConfig = None, prompt_manager: PromptManager = None):
        self.config = config or KOAConfig()
        self.prompt_manager = prompt_manager or PromptManager()
        self.model_name = self.config.get_model_name()
        self.use_ollama = self.config.get_use_ollama()
        self.force_cpu = self.config.get_force_cpu()
        self.llm_runner = None

    def _get_llm_runner(self):
        """Get or create LLM adapter."""
        if self.llm_runner is None:
            from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
            self.llm_runner = LocalLLMAdapter(
                model_name=self.model_name,
                force_cpu=self.force_cpu,
                use_ollama=self.use_ollama
            )
        return self.llm_runner

    def create_discover_function(self):
        """
        Returns a generic LLM-based discovery function compatible with SemanticGraphBuilder.
        
        This function can be used by any domain-specific implementation.
        
        Returns:
            Function: func(conceitos_batch: List[str], area_conhecimento: Optional[str]=None) -> List[Dict]
        """
        runner = self._get_llm_runner()
        pm = self.prompt_manager

        def discover(conceitos_batch, area_conhecimento=None):
            conceitos_str = ', '.join(conceitos_batch[:100])
            area_contexto = f"\nÁrea de conhecimento: {area_conhecimento}" if area_conhecimento else ""
            prompt = pm.get_prompt(
                'semantic_discovery',
                conceitos_str=conceitos_str,
                area_contexto=area_contexto,
                min_relations=1,
                ideal_relations=10,
                min_confidence=0.0,
                max_confidence=1.0
            )

            try:
                text = runner.run(prompt)
                import json, re
                m = re.search(r"\{[\s\S]*\}\s*$", text.strip())
                if m:
                    payload = json.loads(m.group(0))
                else:
                    payload = json.loads(text)

                relations = []
                for r in payload.get('relationships', []):
                    relations.append({
                        'tipo': r.get('tipo'),
                        'origem': r.get('origem'),
                        'destino': r.get('destino'),
                        'explicacao': r.get('explicacao', ''),
                        'confianca': float(r.get('confianca', 0.7))
                    })
                return relations

            except Exception:
                return []

        return discover

    def run_competency_enrichment(self, engine, questions_path: str = None, enricher_class=None):
        """
        Executes CompetencyGraphEnricher.
        
        Args:
            engine: Neo4j engine instance
            questions_path: Path to competency questions file
            enricher_class: Specific enricher class to use (e.g., AcademicCompetencyEnricher)
                           If None, uses BaseCompetencyEnricher
        
        Note: For academic domain, pass AcademicCompetencyEnricher as enricher_class.
        """
        from .competency_enricher import CompetencyGraphEnricher

        enricher = CompetencyGraphEnricher(
            engine=engine,
            questions_path=questions_path,
            enricher_class=enricher_class
        )

        stats = enricher.enrich_from_productions()
        return stats, enricher


# Backward compatibility alias
UnifiedEnricher = BaseUnifiedEnricher
