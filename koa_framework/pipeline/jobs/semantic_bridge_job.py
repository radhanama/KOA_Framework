from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.graph.competency_enricher import CompetencyEnricher
import os

class SemanticBridgeJob(Job):
    """
    Job for creating the semantic bridge ontology.
    """
    def __init__(self, output_file: str, use_local_llm: bool = False):
        self.output_file = output_file
        self.use_local_llm = use_local_llm
        self.enricher = None  # Will be initialized in execute() with proper engine

    def validate(self, box: Box) -> bool:
        """
        Validates if the semantic requirements and bootstrap ontology are in the box.
        """
        return bool(box.semantic_requirements_file and box.ontology_bootstrap_file)

    def execute(self, box: Box) -> Box:
        """
        Executes the semantic bridge creation.
        """
        print("Executing Semantic Bridge Job...")
        output_dir = os.path.dirname(self.output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # Simplified logic from notebook 5
        bridge_content = self.enricher.generate_bridge(
            box.semantic_requirements_file,
            box.ontology_bootstrap_file
        )
        
        bridge_filename = "koa_semantic_bridge.ttl"
        bridge_filepath = os.path.join(self.output_dir, bridge_filename)
        
        with open(bridge_filepath, 'w') as f:
            f.write(bridge_content)
            
        box.semantic_bridge_file = bridge_filepath
        print(f"  Generated semantic bridge file: {bridge_filepath}")
        print("Semantic Bridge Job finished.")
        return box
