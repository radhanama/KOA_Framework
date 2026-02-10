from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
import os
from pathlib import Path

class UFOOnboardingJob(Job):
    """
    Stage 4: UFO Onboarding - Ontological grounding with UFO
    
    Based on new_notebooks/4_KOA_Onboarding_from_UFO.ipynb
    
    Maps contract models to UFO (Unified Foundational Ontology) concepts,
    providing deep ontological grounding for legal relations, roles, and obligations.
    
    This is the most complex stage with:
    - Legal moment extraction (Hohfeldian positions)
    - Agent and role mapping
    - Temporal and causal relations
    - Contract structure grounding
    
    Expects in Box:
        - artifacts['stage3_models']: Prolog files from Stage 3 (bootstrap-guided models)
        - ufo_ontology_file: Path to UFO base ontology
        - output_dir: Directory to save UFO-grounded models
        - gemini_model: Model name (default: gemini-2.0-flash-lite)
    """
    
    def __init__(self):
        pass
    
    def validate(self, box: Box) -> bool:
        """
        Validates if:
        - Stage 3 completed successfully
        - UFO ontology file exists
        """
        if not box.artifacts.get('stage3_completed'):
            print("⚠️  Stage 3 not completed. UFO onboarding requires bootstrap-guided models.")
            return False
        
        if not box.artifacts.get('stage3_models'):
            print("⚠️  No models from Stage 3 found.")
            return False
        
        ufo_file = getattr(box, 'ufo_ontology_file', None)
        if not ufo_file or not os.path.isfile(ufo_file):
            print("⚠️  UFO ontology file not found.")
            return False
        
        return True
    
    def execute(self, box: Box) -> Box:
        """Executes Stage 4: UFO onboarding"""
        print("=== Stage 4: UFO Onboarding ===")
        
        from koa_framework.pipelines.ufo_grounding import build_ufo_model_for_contract
        
        import google.generativeai as genai
        
        output_dir = box.output_dir
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        
        stage3_models = box.artifacts['stage3_models']
        ufo_ontology_file = box.ufo_ontology_file
        
        # Configure Gemini model object (the notebook uses the model object, not a string)
        model_name = getattr(box, 'gemini_model', 'gemini-2.0-flash-lite')
        api_key_env = getattr(box, 'gemini_api_key_env', 'GOOGLE_API_KEY')
        api_key = os.environ.get(api_key_env, '')
        if api_key:
            genai.configure(api_key=api_key)
        gemini_model_obj = genai.GenerativeModel(model_name)
        
        print(f"  📖 UFO Ontology: {Path(ufo_ontology_file).name}")
        print(f"  📖 Models to process: {len(stage3_models)}")
        
        ufo_models = []
        
        # Process each bootstrap-guided model
        for model_path in stage3_models:
            print(f"\n  📄 Processing: {Path(model_path).name}")
            
            try:
                ufo_text = build_ufo_model_for_contract(
                    contract_prolog_path=Path(model_path),
                    base_ontology_path=Path(ufo_ontology_file),
                    gemini_model=gemini_model_obj,
                )
                
                if not ufo_text or len(ufo_text.strip()) < 100:
                    print(f"    ❌ Failed to generate UFO model")
                    continue
                
                # Save UFO model
                contract_id = self._derive_contract_id(Path(model_path).stem)
                output_filename = f"KOA_UFO_{contract_id}.pl"
                output_path = Path(output_dir) / output_filename
                
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(ufo_text)
                
                print(f"    ✅ Saved: {output_filename} ({len(ufo_text):,} chars)")
                ufo_models.append(str(output_path))
                
                # Rate limit politeness
                import time
                time.sleep(2)
                
            except Exception as e:
                print(f"    ❌ Error processing {Path(model_path).name}: {e}")
                import traceback
                traceback.print_exc()
                continue
        
        # Store results
        box.artifacts['stage4_models'] = ufo_models
        box.artifacts['stage4_completed'] = True
        
        print(f"\n✅ Stage 4 complete: {len(ufo_models)} UFO models generated")
        return box
    
    def _derive_contract_id(self, filename_stem: str) -> str:
        """
        Derives contract ID from filename.
        Example: 'KOA_Contrato_OCS_076_2023' -> 'ocs_076_2023'
        """
        import re
        
        # Look for OCS pattern
        match = re.search(r'OCS[_\s]*(\d+)[_\s]*(\d{4})', filename_stem, re.I)
        if match:
            number, year = match.groups()
            return f"ocs_{number}_{year}"
        
        # Fallback: use normalized filename
        contract_id = filename_stem.lower()
        contract_id = re.sub(r'[^a-z0-9]+', '_', contract_id)
        contract_id = contract_id.strip('_')
        
        return contract_id
