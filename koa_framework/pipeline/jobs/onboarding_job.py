from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
import os
from pathlib import Path

class OnboardingJob(Job):
    """
    Stage 1: Initial Onboarding - TXT → Prolog base models
    
    Based on new_notebooks/1_KOA_Onboarding.ipynb
    Uses the new OntologyGenerationAgent with multi-part generation support.
    
    Expects in Box:
        - input_dir: Directory with .txt contracts
        - output_dir: Directory to save generated .pl files
        - gemini_model: Model name (default: gemini-2.0-flash-lite)
        - max_output_tokens: Token limit (default: 8192)
        - temperature: Generation temperature (default: 0.2)
        - max_continuation_calls: Max continuation attempts (default: 6)
    """
    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validates if input directory exists and has .txt files"""
        input_dir = getattr(box, 'input_dir', None)
        if not input_dir or not os.path.isdir(input_dir):
            return False
        
        txt_files = list(Path(input_dir).glob("*.txt"))
        return len(txt_files) > 0

    def execute(self, box: Box) -> Box:
        """Executes Stage 1: Initial onboarding"""
        print("=== Stage 1: Onboarding ===")
        
        # Import here to avoid issues if module doesn't exist yet
        try:
            from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent
        except ImportError:
            print("⚠️  gemini_onboarding module not found. Skipping onboarding.")
            return box
        
        input_dir = box.input_dir
        output_dir = box.output_dir
        
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        # Get configuration from box
        model_name = getattr(box, 'gemini_model', 'gemini-2.0-flash-lite')
        max_output_tokens = getattr(box, 'max_output_tokens', 8192)
        temperature = getattr(box, 'temperature', 0.2)
        max_continuation_calls = getattr(box, 'max_continuation_calls', 6)
        
        generated_files = []
        
        # Process each .txt contract
        for txt_file in Path(input_dir).glob("*.txt"):
            print(f"\n📄 Processing: {txt_file.name}")
            
            # Generate Prolog model
            agent = OntologyGenerationAgent(
                file_path=str(txt_file),
                model_name=model_name,
                max_output_tokens=max_output_tokens,
                temperature=temperature,
                max_continuation_calls=max_continuation_calls
            )
            
            prolog_model = agent.generate_prolog_ontology()
            
            if not prolog_model:
                print(f"  ❌ Failed to generate model for {txt_file.name}")
                continue
            
            # Save to .pl file
            output_filename = txt_file.stem + ".pl"
            output_path = Path(output_dir) / output_filename
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(prolog_model)
            
            print(f"  ✅ Saved: {output_filename}")
            generated_files.append(str(output_path))
        
        # Store results in box
        box.artifacts['stage1_models'] = generated_files
        box.artifacts['stage1_completed'] = True
        
        print(f"\n✅ Stage 1 complete: {len(generated_files)} models generated")
        return box
