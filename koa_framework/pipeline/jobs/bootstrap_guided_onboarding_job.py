from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
import os
import time
from pathlib import Path


class BootstrapGuidedOnboardingJob(Job):
    """
    Stage 3: Bootstrap-Guided Onboarding - Re-onboarding with schema guidance
    
    Based on new_notebooks/3_KOA_Onboarding_from_Bootstrap.ipynb
    
    Uses:
    - The frozen TBox bootstrap from Stage 2 as schema guidance
    - A "gold" .pl model from Stage 1 as few-shot example
    - Raw contract .txt files as input
    
    Produces new, better-structured .pl models that conform to the TBox vocabulary.
    
    Expects in Box:
        - input_dir: Directory with .txt contracts
        - output_dir: Directory to save .pl files
        - ontology_bootstrap_file: Path to bootstrap .pl from Stage 2
        - artifacts['gold_model']: Path to example .pl from Stage 1
        - artifacts['stage2_completed']: Must be True
    """
    
    def __init__(self):
        pass
    
    def validate(self, box: Box) -> bool:
        """Validates if Stage 2 completed and bootstrap + example exist."""
        if not box.artifacts.get('stage2_completed'):
            print("⚠️  Stage 2 not completed. Bootstrap-guided onboarding needs the TBox.")
            return False
        
        bootstrap = getattr(box, 'ontology_bootstrap_file', None)
        if not bootstrap or not os.path.isfile(bootstrap):
            print("⚠️  Bootstrap file not found.")
            return False
        
        gold = box.artifacts.get('gold_model')
        if not gold or not os.path.isfile(gold):
            print("⚠️  Gold model (example) not found.")
            return False
        
        input_dir = getattr(box, 'input_dir', None)
        if not input_dir or not os.path.isdir(input_dir):
            return False
        
        return True
    
    def execute(self, box: Box) -> Box:
        """Executes Stage 3: Bootstrap-guided re-onboarding."""
        print("=== Stage 3: Bootstrap-Guided Onboarding ===")
        
        from koa_framework.pipelines.guided_onboarding import ModelGenerationAgent
        
        input_dir = box.input_dir
        output_dir = box.output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        # Load bootstrap and example
        with open(box.ontology_bootstrap_file, 'r', encoding='utf-8') as f:
            bootstrap_content = f.read()
        
        gold_model_path = box.artifacts['gold_model']
        with open(gold_model_path, 'r', encoding='utf-8') as f:
            example_content = f.read()
        
        model_name = getattr(box, 'gemini_model', 'gemini-2.0-flash-lite')
        
        print(f"  📖 Bootstrap: {Path(box.ontology_bootstrap_file).name}")
        print(f"  📖 Example: {Path(gold_model_path).name}")
        
        generated_files = []
        
        for txt_file in sorted(Path(input_dir).glob("*.txt")):
            print(f"\n  📄 Processing: {txt_file.name}")
            
            agent = ModelGenerationAgent(
                file_path=str(txt_file),
                bootstrap=bootstrap_content,
                example=example_content,
                model_name=model_name,
            )
            
            prolog_model = agent.generate_prolog_model()
            
            if not prolog_model or len(prolog_model.strip()) < 50:
                print(f"    ❌ Failed to generate model")
                continue
            
            # Save: KOA_<stem>.pl
            stem = txt_file.stem.replace(" ", "_")
            output_filename = f"KOA_{stem}.pl"
            output_path = Path(output_dir) / output_filename
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(prolog_model)
            
            print(f"    ✅ Saved: {output_filename}")
            generated_files.append(str(output_path))
            
            # Be polite with API rate limits
            time.sleep(2)
        
        box.artifacts['stage3_models'] = generated_files
        box.artifacts['stage3_completed'] = True
        
        print(f"\n✅ Stage 3 complete: {len(generated_files)} bootstrap-guided models generated")
        return box
