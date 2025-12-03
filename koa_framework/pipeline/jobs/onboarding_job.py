from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
from koa_framework.persistence.persister import Persister
import os

class OnboardingJob(Job):
    """
    Job for onboarding documents and persisting the knowledge.
    """
    def __init__(self, input_dir: str, persister: Persister, use_local_llm: bool = False):
        self.input_dir = input_dir
        self.persister = persister
        self.use_local_llm = use_local_llm
        # This would be initialized with proper configuration
        self.llm_adapter = LocalLLMAdapter() if use_local_llm else None 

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
                with open(file_path, 'r') as f:
                    text_content = f.read()
                
                # Generate abstract knowledge representation
                knowledge_content = self.llm_adapter.generate_knowledge(text_content)
                
                # Use the persister to save the knowledge
                document_id = os.path.splitext(filename)[0]
                self.persister.save(document_id, knowledge_content)
                print(f"  Persisted knowledge for {filename}")

        # Store the persister in the box for other jobs to use
        box.artifacts['persister'] = self.persister
        print("Onboarding Job finished.")
        return box
