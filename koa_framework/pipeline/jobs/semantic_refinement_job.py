from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.semantic_refinement import SemanticRefinementAgent
from koa_framework.persistence.persister import Persister
import os

class SemanticRefinementJob(Job):
    """
    Job for refining base ontologies with semantic requirements.
    
    This implements the two-stage process from Notebook 1:
    1. OnboardingJob creates base ontologies
    2. SemanticRefinementJob refines them with semantic rules
    """
    
    def __init__(self, semantic_rules_file: str):
        """
        Initialize the semantic refinement job.
        
        Args:
            semantic_rules_file: Path to Prolog file with semantic rules
        """
        self.semantic_rules_file = semantic_rules_file
        self.refinement_agent = SemanticRefinementAgent()
    
    def validate(self, box: Box) -> bool:
        """
        Validates if:
        - A persister exists with base ontologies
        - Semantic rules file exists
        """
        return (
            'persister' in box.artifacts and 
            isinstance(box.artifacts['persister'], Persister) and
            os.path.isfile(self.semantic_rules_file)
        )
    
    def execute(self, box: Box) -> Box:
        """
        Executes semantic refinement on all base ontologies.
        """
        print("Executing Semantic Refinement Job...")
        
        persister = box.artifacts['persister']
        all_knowledge = persister.load_all()
        
        if not all_knowledge:
            print("  No base ontologies found. Skipping refinement.")
            return box
        
        # Load semantic rules
        with open(self.semantic_rules_file, 'r') as f:
            semantic_rules = f.read()
        
        # Refine each ontology
        refined_count = 0
        for doc_id, base_content in all_knowledge.items():
            print(f"  Refining {doc_id}...")
            
            # Apply semantic refinement
            refined_content = self.refinement_agent.refine(
                base_ontology=base_content,
                semantic_rules=semantic_rules
            )
            
            # Save refined version (overwrite base or save with different ID)
            persister.save(f"{doc_id}_refined", refined_content)
            refined_count += 1
        
        print(f"  Refined {refined_count} ontologies with semantic rules.")
        print("Semantic Refinement Job finished.")
        return box
