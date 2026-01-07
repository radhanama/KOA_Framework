from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
from koa_framework.persistence.persister import Persister
from koa_framework.prompts.prompt_templates import BOOTSTRAP_GUIDED_GENERATION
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
        
        # Initialize local LLM adapter (if needed)
        llm_adapter = None
        if use_local_llm:
            llm_adapter = LocalLLMAdapter(
                model_name=getattr(box, 'ollama_model', 'qwen2.5:3b'),
                use_ollama=True
            )
        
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
                    llm_adapter,
                    bootstrap_guided_prompt=getattr(box, 'bootstrap_guided_prompt', None),
                    gemini_model=getattr(box, 'gemini_model', None),
                    gemini_api_key_env=getattr(box, 'gemini_api_key_env', 'GOOGLE_API_KEY'),
                )
                
                # Save using persister
                document_id = os.path.splitext(filename)[0]
                persister.save(document_id, knowledge_content)
                print(f"  Generated bootstrap-guided ontology for {filename}")
        
        # Store persister in box
        box.artifacts['persister'] = persister
        try:
            box.knowledge_documents = persister.get_file_paths()
        except Exception:
            box.knowledge_documents = []
        print("Bootstrap-Guided Onboarding Job finished.")
        return box
    
    def _generate_guided_knowledge(
        self, 
        text_content: str, 
        bootstrap_schema: str,
        example_ontology: str,
        use_local_llm: bool,
        llm_adapter,
        bootstrap_guided_prompt: str | None = None,
        gemini_model: str | None = None,
        gemini_api_key_env: str = 'GOOGLE_API_KEY',
    ) -> str:
        """
        Generate knowledge using bootstrap schema as a guide.
        """
        prompt_template = bootstrap_guided_prompt or BOOTSTRAP_GUIDED_GENERATION
        model_example = example_ontology or ""

        prompt = prompt_template.format(
            ontology_bootstrap=bootstrap_schema,
            model_example=model_example,
            content=text_content,
        )

        if use_local_llm:
            return llm_adapter.generate(prompt, max_tokens=3000, temperature=0.3)

        import google.generativeai as genai
        api_key = os.environ.get(gemini_api_key_env) or os.environ.get('GOOGLE_API_KEY') or os.environ.get('GEMINI_API_KEY')
        if not api_key:
            raise ValueError(f"Missing Gemini API key in env var {gemini_api_key_env} (or GOOGLE_API_KEY/GEMINI_API_KEY)")

        genai.configure(api_key=api_key)
        model_name = gemini_model or os.environ.get('GEMINI_MODEL') or 'gemini-2.0-flash-lite'
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(prompt)
        return getattr(response, 'text', '') or ""
