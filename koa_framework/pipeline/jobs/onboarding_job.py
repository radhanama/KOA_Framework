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
        llm_adapter = None
        if use_local_llm:
            llm_adapter = LocalLLMAdapter(
                model_name=getattr(box, 'ollama_model', 'qwen2.5:3b'),
                use_ollama=True
            )

        for filename in os.listdir(input_dir):
            if filename.endswith(".txt"):
                file_path = os.path.join(input_dir, filename)
                
                # Generate knowledge using appropriate method
                with open(file_path, 'r', encoding='utf-8') as f:
                    text_content = f.read()

                if use_local_llm:
                    knowledge_content = llm_adapter.generate_knowledge(
                        text_content,
                        prompt_template=custom_prompt,
                    )
                else:
                    # Use Gemini API-based generation
                    agent = OntologyGenerationAgent(
                        use_local_llm=False,
                        model_name=getattr(box, 'gemini_model', 'gemini-2.0-flash-lite'),
                        api_key_env=getattr(box, 'gemini_api_key_env', 'GOOGLE_API_KEY'),
                    )
                    # Use the same prompt template as local path
                    prompt = custom_prompt.format(content=text_content)
                    response = agent._get_model().generate_content(prompt)
                    knowledge_content = getattr(response, 'text', '') or ''
                
                # Use the persister to save the knowledge
                document_id = os.path.splitext(filename)[0]
                persister.save(document_id, knowledge_content)
                print(f"  Persisted knowledge for {filename}")

        # Store the persister in the box for other jobs to use
        box.artifacts['persister'] = persister
        try:
            box.knowledge_documents = persister.get_file_paths()
        except Exception:
            box.knowledge_documents = []
        print("Onboarding Job finished.")
        return box
