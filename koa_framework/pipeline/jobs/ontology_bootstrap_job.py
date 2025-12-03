from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.ontology_generation import OntologyGenerator
from koa_framework.persistence.persister import Persister
import os

class OntologyBootstrapJob(Job):
    """
    Job for creating a bootstrap ontology from persisted knowledge.
    """
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        self.ontology_generator = OntologyGenerator()

    def validate(self, box: Box) -> bool:
        """
        Validates if a persister is available in the box.
        """
        return 'persister' in box.artifacts and isinstance(box.artifacts['persister'], Persister)

    def execute(self, box: Box) -> Box:
        """
        Executes the ontology bootstrap process.
        """
        print("Executing Ontology Bootstrap Job...")
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        persister = box.artifacts['persister']
        all_knowledge = persister.load_all()

        if not all_knowledge:
            print("  No knowledge found in persister. Skipping job.")
            return box

        # Using the first knowledge item as a template
        template_knowledge = next(iter(all_knowledge.values()))
        
        # The generator now receives the raw knowledge content
        ttl_content = self.ontology_generator.generate_from_knowledge(template_knowledge)
        
        bootstrap_filename = "koa_ontology_bootstrap.ttl"
        bootstrap_filepath = os.path.join(self.output_dir, bootstrap_filename)
        
        with open(bootstrap_filepath, 'w') as f:
            f.write(ttl_content)
            
        box.ontology_bootstrap_file = bootstrap_filepath
        print(f"  Generated ontology bootstrap file: {bootstrap_filepath}")
        print("Ontology Bootstrap Job finished.")
        return box
