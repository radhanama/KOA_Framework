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
    """
    def __init__(self, input_dir: str, persister: Persister, use_local_llm: bool = False, custom_prompt: str = None):
        self.input_dir = input_dir
        self.persister = persister
        self.use_local_llm = use_local_llm
        self.custom_prompt = custom_prompt or ONBOARDING_GENERATE_MODEL
        # Use LocalLLMAdapter for local, OntologyGenerationAgent for API
        if use_local_llm:
            self.llm_adapter = LocalLLMAdapter(use_ollama=True)
        else:
            self.llm_adapter = None  # Will use OntologyGenerationAgent per file 

    def validate(self, box: Box) -> bool:
        """
        Validates if the input directory exists.
        """
        return os.path.isdir(self.input_dir)

    def execute(self, box: Box) -> Box:
        """
        Executes the onboarding process.
        """
        print("Executing Onboarding Job...")

        for filename in os.listdir(self.input_dir):
            if filename.endswith(".txt"):
                file_path = os.path.join(self.input_dir, filename)
                
                # Generate knowledge using appropriate method
                if self.use_local_llm:
                    with open(file_path, 'r') as f:
                        text_content = f.read()
                    knowledge_content = self.llm_adapter.generate_knowledge(text_content)
                else:
                    # Use OntologyGenerationAgent for API-based generation
                    agent = OntologyGenerationAgent(use_local_llm=False)
                    knowledge_content = agent.generate_from_file(file_path)
                
                # Use the persister to save the knowledge
                document_id = os.path.splitext(filename)[0]
                self.persister.save(document_id, knowledge_content)
                print(f"  Persisted knowledge for {filename}")

        # Store the persister in the box for other jobs to use
        box.artifacts['persister'] = self.persister
        print("Onboarding Job finished.")
        return box
