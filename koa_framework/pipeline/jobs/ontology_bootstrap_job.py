from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
import os
from pathlib import Path


class OntologyBootstrapJob(Job):
    """
    Stage 2: Ontology Bootstrapping - .pl gold model → frozen TBox
    
    Based on new_notebooks/2_KOA_Ontology_Bootstrapping.ipynb
    
    This is PURE PYTHON — no LLM calls.
    Takes the first .pl model from Stage 1 as the "gold standard" and
    extracts a frozen TBox (schema-only Prolog module) with:
    - Predicate signatures
    - Allowed metadata keys
    - Allowed fact types
    
    Expects in Box:
        - artifacts['stage1_models']: List of .pl file paths from Stage 1
        - output_dir: Directory to save bootstrap file
    """
    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Validates if Stage 1 produced .pl models."""
        models = box.artifacts.get('stage1_models', [])
        if not models:
            print("⚠️  No Stage 1 models found. Bootstrap needs at least one .pl file.")
            return False
        # Check at least one file exists
        return any(os.path.isfile(m) for m in models)

    def execute(self, box: Box) -> Box:
        """Executes Stage 2: Ontology bootstrapping (pure Python, no LLM)."""
        print("=== Stage 2: Ontology Bootstrapping ===")
        
        from koa_framework.pipelines.tbox_bootstrap import generate_ontology_bootstrap
        
        output_dir = box.output_dir
        os.makedirs(output_dir, exist_ok=True)
        
        # Use the first model as gold standard
        models = box.artifacts['stage1_models']
        gold_model = next(m for m in models if os.path.isfile(m))
        print(f"  📖 Gold model: {Path(gold_model).name}")
        
        bootstrap_filename = "KOA_ontology_bootstrap.pl"
        bootstrap_filepath = os.path.join(output_dir, bootstrap_filename)
        
        tbox_content = generate_ontology_bootstrap(gold_model, bootstrap_filepath)
        
        box.ontology_bootstrap_file = bootstrap_filepath
        box.artifacts['stage2_completed'] = True
        box.artifacts['gold_model'] = gold_model
        
        print(f"  ✅ Generated bootstrap: {bootstrap_filename}")
        print(f"     ({len(tbox_content)} chars)")
        return box
