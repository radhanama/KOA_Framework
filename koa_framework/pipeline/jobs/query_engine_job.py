from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.query.hybrid_engine import HybridEngine
from koa_framework.persistence.persister import Persister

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
        
        # Simplified logic from notebook 6
        hybrid_engine = HybridEngine()
        # The engine now needs a method to load from abstract knowledge
        hybrid_engine.load_knowledge(all_knowledge)
        hybrid_engine.load_semantic_bridge(box.semantic_bridge_file)
        
        box.artifacts['query_engine'] = hybrid_engine
        print("  Hybrid Query Engine initialized and added to artifacts.")
        print("Query Engine Job finished.")
        return box
