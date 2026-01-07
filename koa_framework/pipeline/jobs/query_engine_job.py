from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.query.hybrid_engine import HybridEngine
from koa_framework.query.clarification_engine import ClarificationEngine, ConversationalQueryEngine

class QueryEngineJob(Job):
    """
    Job for initializing the hybrid query engine.
    
    Expects in Box:
        - artifacts['persister']: Persister with knowledge
        - semantic_bridge_file: Path to semantic bridge
        - use_local_llm: Boolean flag for LLM choice (optional)
    """
    def __init__(self):
        pass
    
    def validate(self, box: Box) -> bool:
        """
        Validates if the persister and semantic bridge are in the box.
        """
        return 'persister' in box.artifacts and box.semantic_bridge_file

    def execute(self, box: Box) -> Box:
        """
        Initializes the hybrid query engine.
        """
        print("Executing Query Engine Job...")
        
        persister = box.artifacts['persister']
        all_knowledge = persister.load_all()
        
        hybrid_engine = HybridEngine()
        hybrid_engine.load_knowledge(all_knowledge)
        hybrid_engine.load_semantic_bridge(box.semantic_bridge_file)

        # Add clarification support (Notebook 6)
        use_local_llm = getattr(box, 'use_local_llm', False)
        clarification_engine = ClarificationEngine(
            semantic_requirements_file=getattr(box, 'semantic_requirements_file', None),
            use_local_llm=use_local_llm,
            gemini_model=getattr(box, 'gemini_model', 'gemini-2.0-flash-lite'),
            api_key_env=getattr(box, 'gemini_api_key_env', 'GOOGLE_API_KEY'),
        )
        conversational_engine = ConversationalQueryEngine(
            hybrid_engine=hybrid_engine,
            clarification_engine=clarification_engine,
        )

        box.artifacts['hybrid_engine'] = hybrid_engine
        box.artifacts['clarification_engine'] = clarification_engine
        box.artifacts['query_engine'] = conversational_engine
        print("  Conversational Query Engine initialized and added to artifacts.")
        print("Query Engine Job finished.")
        return box
