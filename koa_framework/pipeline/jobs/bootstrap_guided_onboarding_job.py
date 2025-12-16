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
    
    Expects in Box:
        - input_dir: Directory with input documents
        - persister: Persister instance
        - ontology_bootstrap_file: Path to bootstrap ontology
        - use_local_llm: Boolean flag for LLM choice
        - example_ontology_path: Optional example ontology (optional)
    """
    
    def __init__(self):
        pass
    
    def validate(self, box: Box) -> bool:
        """
        Validates if:
        - Input directory exists
        - Bootstrap ontology exists in the box
        """
        input_dir = getattr(box, 'input_dir', None)
        return (
            input_dir and os.path.isdir(input_dir) and
            box.ontology_bootstrap_file and
            os.path.isfile(box.ontology_bootstrap_file)
        )
    
    def execute(self, box: Box) -> Box:
        """
        Executes bootstrap-guided onboarding.
        """
        print("Executing Bootstrap-Guided Onboarding Job...")
        
        # Get configuration from Box
        input_dir = box.input_dir
        persister = box.persister
        use_local_llm = getattr(box, 'use_local_llm', False)
        example_ontology_path = getattr(box, 'example_ontology_path', None)
        
        # Initialize LLM adapter
        if use_local_llm:
            llm_adapter = LocalLLMAdapter(use_ollama=True)
        else:
            llm_adapter = None  # Will use OntologyGenerationAgent per file
        
        # Load bootstrap ontology
        with open(box.ontology_bootstrap_file, 'r') as f:
            bootstrap_schema = f.read()
        
        # Load example ontology if provided
        example_ontology = None
        if example_ontology_path and os.path.isfile(example_ontology_path):
            with open(example_ontology_path, 'r') as f:
                example_ontology = f.read()
            print(f"  Using example ontology from {example_ontology_path}")
        
        # Process each document
        for filename in os.listdir(input_dir):
            if filename.endswith(".txt"):
                file_path = os.path.join(input_dir, filename)
                with open(file_path, 'r') as f:
                    text_content = f.read()
                
                # Generate knowledge guided by bootstrap schema
                knowledge_content = self._generate_guided_knowledge(
                    text_content,
                    bootstrap_schema,
                    example_ontology,
                    use_local_llm,
                    llm_adapter
                )
                
                # Save using persister
                document_id = os.path.splitext(filename)[0]
                persister.save(document_id, knowledge_content)
                print(f"  Generated bootstrap-guided ontology for {filename}")
        
        # Store persister in box
        box.artifacts['persister'] = persister
        print("Bootstrap-Guided Onboarding Job finished.")
        return box
    
    def _generate_guided_knowledge(
        self, 
        text_content: str, 
        bootstrap_schema: str,
        example_ontology: str,
        use_local_llm: bool,
        llm_adapter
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
        
        if use_local_llm:
            return llm_adapter.generate(
                prompt, 
                system_prompt=system_prompt,
                max_tokens=3000
            )
        else:
            # Use API-based generation
            agent = OntologyGenerationAgent(use_local_llm=False)
            return agent.generate_from_text(text_content, bootstrap_schema=bootstrap_schema
        )
