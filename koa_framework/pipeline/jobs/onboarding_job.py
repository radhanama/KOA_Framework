from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
from koa_framework.onboarding.ontology_generation import OntologyGenerationAgent
from koa_framework.persistence.persister import Persister
from koa_framework.prompts.prompt_templates import ONBOARDING_GENERATE_MODEL
import os

class OnboardingJob(Job):
    """
    Job for onboarding documents and persisting the knowledge.
    
    Expects in Box:
        - input_dir: Directory with input documents
        - persister: Persister instance
        - use_local_llm: Boolean flag for LLM choice
        - custom_prompt: Optional custom prompt (default: ONBOARDING_GENERATE_MODEL)
    """
    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """
        Validates if the input directory exists.
        """
        input_dir = getattr(box, 'input_dir', None)
        return input_dir and os.path.isdir(input_dir)

    def execute(self, box: Box) -> Box:
        """
        Executes the onboarding process.
        """
        print("Executing Onboarding Job...")
        
        # Get configuration from Box
        input_dir = box.input_dir
        persister = box.persister
        use_local_llm = getattr(box, 'use_local_llm', False)
        custom_prompt = getattr(box, 'custom_prompt', ONBOARDING_GENERATE_MODEL)
        
        # Initialize LLM adapter
        if use_local_llm:
            llm_adapter = LocalLLMAdapter(use_ollama=True)
        else:
            llm_adapter = None  # Will use OntologyGenerationAgent per file

        for filename in os.listdir(input_dir):
            if filename.endswith(".txt"):
                file_path = os.path.join(input_dir, filename)
                
                # Generate knowledge using appropriate method
                if use_local_llm:
                    with open(file_path, 'r') as f:
                        text_content = f.read()
                    knowledge_content = llm_adapter.generate_knowledge(text_content)
                else:
                    # Use OntologyGenerationAgent for API-based generation
                    agent = OntologyGenerationAgent(use_local_llm=False)
                    knowledge_content = agent.generate_from_file(file_path)
                
                # Use the persister to save the knowledge
                document_id = os.path.splitext(filename)[0]
                persister.save(document_id, knowledge_content)
                print(f"  Persisted knowledge for {filename}")

        # Store the persister in the box for other jobs to use
        box.artifacts['persister'] = persister
        print("Onboarding Job finished.")
        return box
