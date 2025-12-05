from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
from koa_framework.onboarding.ontology_generation import OntologyGenerationAgent
from koa_framework.persistence.persister import Persister
import os

class BootstrapGuidedOnboardingJob(Job):
    """
    Job for onboarding documents using a bootstrap ontology as a guide.
    
    This implements the approach from Notebook 3:
    - Uses the bootstrap ontology schema to guide knowledge extraction
    - Produces more consistent ontologies aligned with predefined structure
    """
    
    def __init__(self, input_dir: str, persister: Persister, example_ontology_path: str = None, use_local_llm: bool = False):
        """
        Initialize bootstrap-guided onboarding.
        
        Args:
            input_dir: Directory with input text documents
            persister: Persister for saving generated knowledge
            example_ontology_path: Optional path to example ontology for few-shot learning
            use_local_llm: Whether to use local LLM instead of API
        """
        self.input_dir = input_dir
        self.persister = persister
        self.example_ontology_path = example_ontology_path
        self.use_local_llm = use_local_llm
        # Use LocalLLMAdapter for local, OntologyGenerationAgent for API
        if use_local_llm:
            self.llm_adapter = LocalLLMAdapter(use_ollama=True)
        else:
            self.llm_adapter = None  # Will use OntologyGenerationAgent per file
    
    def validate(self, box: Box) -> bool:
        """
        Validates if:
        - Input directory exists
        - Bootstrap ontology exists in the box
        """
        return (
            os.path.isdir(self.input_dir) and
            box.ontology_bootstrap_file and
            os.path.isfile(box.ontology_bootstrap_file)
        )
    
    def execute(self, box: Box) -> Box:
        """
        Executes bootstrap-guided onboarding.
        """
        print("Executing Bootstrap-Guided Onboarding Job...")
        
        # Load bootstrap ontology
        with open(box.ontology_bootstrap_file, 'r') as f:
            bootstrap_schema = f.read()
        
        # Load example ontology if provided
        example_ontology = None
        if self.example_ontology_path and os.path.isfile(self.example_ontology_path):
            with open(self.example_ontology_path, 'r') as f:
                example_ontology = f.read()
            print(f"  Using example ontology from {self.example_ontology_path}")
        
        # Process each document
        for filename in os.listdir(self.input_dir):
            if filename.endswith(".txt"):
                file_path = os.path.join(self.input_dir, filename)
                with open(file_path, 'r') as f:
                    text_content = f.read()
                
                # Generate knowledge guided by bootstrap schema
                knowledge_content = self._generate_guided_knowledge(
                    text_content,
                    bootstrap_schema,
                    example_ontology
                )
                
                # Save using persister
                document_id = os.path.splitext(filename)[0]
                self.persister.save(document_id, knowledge_content)
                print(f"  Generated bootstrap-guided ontology for {filename}")
        
        # Store persister in box
        box.artifacts['persister'] = self.persister
        print("Bootstrap-Guided Onboarding Job finished.")
        return box
    
    def _generate_guided_knowledge(
        self, 
        text_content: str, 
        bootstrap_schema: str,
        example_ontology: str = None
    ) -> str:
        """
        Generate knowledge using bootstrap schema as a guide.
        """
        system_prompt = """You are a knowledge extraction expert.
Extract structured knowledge from text following the provided ontology schema.
Ensure consistency with the schema structure and predicate definitions."""
        
        prompt = f"""Convert the following text into a structured knowledge representation.

BOOTSTRAP ONTOLOGY SCHEMA (follow this structure):
{bootstrap_schema[:1500]}...

"""
        
        # Add example if available (few-shot learning)
        if example_ontology:
            prompt += f"""
EXAMPLE OUTPUT (use this as a reference):
{example_ontology[:1000]}...

"""
        
        prompt += f"""
TEXT TO ANALYZE:
{text_content}

Generate knowledge following the bootstrap schema structure:"""
        
        return self.llm_adapter.generate(
            prompt, 
            system_prompt=system_prompt,
            max_tokens=3000
        )
