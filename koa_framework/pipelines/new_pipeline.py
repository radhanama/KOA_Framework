"""
KOA Framework - New Pipeline Implementation
Based on new_notebooks (1-6)

Implements the complete 6-stage pipeline:
1. Onboarding (TXT → Prolog base)
2. Ontology Bootstrapping (TBox congelada)
3. Onboarding from Bootstrap (re-onboarding consistente)
4. Onboarding from UFO (fundamentação ontológica)
5. Semantic Unpacking (requisitos semânticos)
6. Semantic Ground Bootstrapping (ponte semântica)
"""

import os
import re
import time
import json
import yaml
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from collections import Counter, defaultdict
from dataclasses import dataclass

try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("Warning: google-generativeai not installed. Install with: pip install google-generativeai")


@dataclass
class PipelineConfig:
    """Configuration for KOA New Pipeline"""
    contracts_txt_dir: str
    output_dir: str
    requirements_txt_file: str
    ufo_ontology_file: str
    gemini_api_key: str
    gemini_model: str = "gemini-2.0-flash-lite"
    domain: str = "contratos"
    language: str = "pt"
    max_output_tokens: int = 8192
    temperature: float = 0.2
    max_continuation_calls: int = 6
    sleep_seconds: int = 3


class KOANewPipeline:
    """
    Main pipeline orchestrator for the new KOA Framework process.
    
    Executes all 6 stages of the pipeline in sequence.
    """
    
    def __init__(self, config: Optional[PipelineConfig] = None, **kwargs):
        """
        Initialize pipeline with configuration.
        
        Args:
            config: PipelineConfig object
            **kwargs: Alternative way to pass config parameters
        """
        if config is None:
            config = PipelineConfig(**kwargs)
        
        self.config = config
        self.contracts_txt_dir = Path(config.contracts_txt_dir)
        self.output_dir = Path(config.output_dir)
        self.requirements_txt_file = Path(config.requirements_txt_file)
        self.ufo_ontology_file = Path(config.ufo_ontology_file)
        
        # Setup Gemini
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai is required. Install with: pip install google-generativeai")
        
        if not config.gemini_api_key:
            raise ValueError("GOOGLE_API_KEY is required")
        
        genai.configure(api_key=config.gemini_api_key)
        self.model = genai.GenerativeModel(config.gemini_model)
        
        # Results tracking
        self.results = {
            "stage1_onboarding": [],
            "stage2_bootstrap": None,
            "stage3_onboarding_bootstrap": [],
            "stage4_onboarding_ufo": [],
            "stage5_semantic_unpacking": None,
            "stage6_semantic_ground": None,
        }
    
    def run_full_pipeline(self, contract_files: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Execute the complete 6-stage pipeline.
        
        Args:
            contract_files: Optional list of specific contract files to process.
                          If None, processes all .txt files in contracts_txt_dir.
        
        Returns:
            Dictionary with results from each stage
        """
        print("="*80)
        print("KOA Framework - New Pipeline Execution")
        print("="*80)
        print(f"Contracts directory: {self.contracts_txt_dir}")
        print(f"Output directory: {self.output_dir}")
        print(f"Domain: {self.config.domain}")
        print(f"Language: {self.config.language}")
        print("="*80)
        
        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Get contract files
        if contract_files is None:
            contract_files = sorted(self.contracts_txt_dir.glob("*.txt"))
        else:
            contract_files = [self.contracts_txt_dir / f for f in contract_files]
        
        print(f"\n📄 Found {len(contract_files)} contract files to process")
        for cf in contract_files:
            print(f"  - {cf.name}")
        
        # Stage 1: Initial Onboarding
        print("\n" + "="*80)
        print("STAGE 1: Initial Onboarding (TXT → Prolog base)")
        print("="*80)
        stage1_results = self.stage1_onboarding(contract_files[:2])  # Process first 2 for bootstrap
        self.results["stage1_onboarding"] = stage1_results
        
        # Stage 2: Ontology Bootstrapping
        print("\n" + "="*80)
        print("STAGE 2: Ontology Bootstrapping (TBox congelada)")
        print("="*80)
        if stage1_results:
            stage2_result = self.stage2_bootstrap(stage1_results[0])  # Use first contract as "gold"
            self.results["stage2_bootstrap"] = stage2_result
        else:
            print("⚠️ No contracts processed in Stage 1. Skipping Stage 2.")
        
        # Stage 3: Onboarding from Bootstrap
        print("\n" + "="*80)
        print("STAGE 3: Onboarding from Bootstrap (re-onboarding)")
        print("="*80)
        if self.results["stage2_bootstrap"]:
            stage3_results = self.stage3_onboarding_bootstrap(contract_files)
            self.results["stage3_onboarding_bootstrap"] = stage3_results
        else:
            print("⚠️ Stage 2 not completed. Skipping Stage 3.")
        
        # Stage 4: Onboarding from UFO
        print("\n" + "="*80)
        print("STAGE 4: Onboarding from UFO (fundamentação ontológica)")
        print("="*80)
        if self.results["stage3_onboarding_bootstrap"]:
            stage4_results = self.stage4_onboarding_ufo()
            self.results["stage4_onboarding_ufo"] = stage4_results
        else:
            print("⚠️ Stage 3 not completed. Skipping Stage 4.")
        
        # Stage 5: Semantic Unpacking
        print("\n" + "="*80)
        print("STAGE 5: Semantic Unpacking (requisitos semânticos)")
        print("="*80)
        if self.requirements_txt_file.exists():
            stage5_result = self.stage5_semantic_unpacking()
            self.results["stage5_semantic_unpacking"] = stage5_result
        else:
            print(f"⚠️ Requirements file not found: {self.requirements_txt_file}")
        
        # Stage 6: Semantic Ground Bootstrapping
        print("\n" + "="*80)
        print("STAGE 6: Semantic Ground Bootstrapping (ponte semântica)")
        print("="*80)
        if self.results["stage5_semantic_unpacking"] and self.results["stage4_onboarding_ufo"]:
            stage6_result = self.stage6_semantic_ground()
            self.results["stage6_semantic_ground"] = stage6_result
        else:
            print("⚠️ Stages 4 or 5 not completed. Skipping Stage 6.")
        
        print("\n" + "="*80)
        print("✅ Pipeline execution completed!")
        print("="*80)
        self._print_summary()
        
        return self.results
    
    def stage1_onboarding(self, contract_files: List[Path]) -> List[Dict[str, Any]]:
        """
        Stage 1: Initial Onboarding - Extract knowledge from contracts into Prolog base models.
        
        For each contract TXT file:
        - Read content
        - Call Gemini to generate Prolog model
        - Handle multi-part generation if needed
        - Save to KOA_<contract>.pl
        """
        try:
            from .gemini_onboarding import OntologyGenerationAgent
        except ImportError:
            print("⚠️ Stage 1 module not fully implemented yet")
            return []
        
        results = []
        for contract_file in contract_files:
            print(f"\n📝 Processing: {contract_file.name}")
            
            stem = contract_file.stem.replace(" ", "_")
            output_file = self.output_dir / f"KOA_{stem}.pl"
            
            agent = OntologyGenerationAgent(
                file_path=str(contract_file),
                model_name=self.config.gemini_model,
                max_output_tokens=self.config.max_output_tokens,
                temperature=self.config.temperature,
                max_continuation_calls=self.config.max_continuation_calls
            )
            
            prolog_model = agent.generate_prolog_ontology()
            
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(prolog_model)
            
            print(f"✅ Saved: {output_file.name} ({len(prolog_model)} chars)")
            
            results.append({
                "contract_file": str(contract_file),
                "output_file": str(output_file),
                "size": len(prolog_model)
            })
        
        return results
    
    def stage2_bootstrap(self, gold_contract: Dict[str, Any]) -> Dict[str, Any]:
        """
        Stage 2: Ontology Bootstrapping - Create frozen TBox from a "gold" contract.
        
        - Extract predicate signatures
        - Collect allowed metadata keys and fact types
        - Generate frozen vocabulary (TBox)
        - Save to KOA_ontology_bootstrap.pl
        """
        try:
            from .tbox_bootstrap import generate_ontology_bootstrap
        except (ImportError, AttributeError):
            from .stage_placeholders import generate_ontology_bootstrap
        
        print(f"\n🏆 Using gold contract: {Path(gold_contract['output_file']).name}")
        
        bootstrap_file = self.output_dir / "KOA_ontology_bootstrap.pl"
        
        result = generate_ontology_bootstrap(
            prolog_input_path=gold_contract['output_file'],
            prolog_output_path=str(bootstrap_file),
            base_iri="http://example.org/koa#"
        )
        
        print(f"✅ Bootstrap TBox generated: {bootstrap_file.name}")
        print(f"  - {result['num_predicates']} predicates")
        print(f"  - {result['num_metadata_keys']} metadata keys")
        print(f"  - {result['num_fact_types']} fact types")
        
    def stage3_onboarding_bootstrap(self, contract_files: List[Path]) -> List[Dict[str, Any]]:
        """
        Stage 3: Onboarding from Bootstrap - Re-process contracts with consistent structure.
        
        For each contract:
        - Use bootstrap + example for consistency
        - Generate Prolog model following frozen TBox
        - Save to KOA_<contract>_bootstrap.pl
        """
        try:
            from .guided_onboarding import ModelGenerationAgent
        except (ImportError, AttributeError):
            from .stage_placeholders import ModelGenerationAgent
        - Save to KOA_<contract>_bootstrap.pl
        """
        from .guided_onboarding import ModelGenerationAgent
        
        bootstrap_file = self.output_dir / "KOA_ontology_bootstrap.pl"
        
        if not bootstrap_file.exists():
            raise FileNotFoundError(f"Bootstrap file not found: {bootstrap_file}")
        
        with open(bootstrap_file, "r", encoding="utf-8") as f:
            bootstrap_content = f.read()
        
        # Use first generated model as example
        example_file = Path(self.results["stage1_onboarding"][0]["output_file"])
        with open(example_file, "r", encoding="utf-8") as f:
            example_content = f.read()
        
        results = []
        for contract_file in contract_files:
            # Skip the example file
            stem = contract_file.stem.replace(" ", "_")
            if f"KOA_{stem}.pl" == example_file.name:
                print(f"\n⏭️ Skipping example file: {contract_file.name}")
                continue
            
            print(f"\n📝 Processing with bootstrap: {contract_file.name}")
            
            output_file = self.output_dir / f"KOA_{stem}_bootstrap.pl"
            
            agent = ModelGenerationAgent(
                file_path=str(contract_file),
                bootstrap=bootstrap_content,
                example=example_content,
                model_name=self.config.gemini_model,
                sleep_seconds=self.config.sleep_seconds,
                max_parts=2
            )
            
            prolog_model = agent.generate_prolog_model()
            
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(prolog_model)
            
            print(f"✅ Saved: {output_file.name} ({len(prolog_model)} chars)")
            
            results.append({
                "contract_file": str(contract_file),
    def stage4_onboarding_ufo(self) -> List[Dict[str, Any]]:
        """
        Stage 4: Onboarding from UFO - Add ontological grounding with UFO.
        
        For each contract from Stage 3:
        - Load UFO ontology base
        - Generate deterministic ABox (UFO-only)
        - Optional LLM enrichment (normative interpretation)
        - Include trace of original facts
        - Materialize correlations
        - Add KOA predicates inventory
        - Save to KOA_UFO_<contract>.pl
        """
        try:
            from .ufo_grounding import build_ufo_model_for_contract
        except (ImportError, AttributeError):
            from .stage_placeholders import build_ufo_model_for_contract
        - Include trace of original facts
        - Materialize correlations
        - Add KOA predicates inventory
        - Save to KOA_UFO_<contract>.pl
        """
        from .ufo_grounding import build_ufo_model_for_contract
        
        if not self.ufo_ontology_file.exists():
            raise FileNotFoundError(f"UFO ontology file not found: {self.ufo_ontology_file}")
        
        results = []
        for contract_result in self.results["stage3_onboarding_bootstrap"]:
            contract_file = Path(contract_result["output_file"])
            print(f"\n🔮 Adding UFO grounding: {contract_file.name}")
            
            contract_id = self._derive_contract_id(contract_file)
            output_file = self.output_dir / f"KOA_UFO_{contract_id}.pl"
            
            ufo_model = build_ufo_model_for_contract(
                contract_prolog_path=contract_file,
                base_ontology_path=self.ufo_ontology_file,
                gemini_model=self.model,
                max_clauses_for_llm=25
            )
            
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(ufo_model)
            
            print(f"✅ Saved: {output_file.name} ({len(ufo_model)} chars)")
            
    def stage5_semantic_unpacking(self) -> Dict[str, Any]:
        """
        Stage 5: Semantic Unpacking - Extract semantic requirements from user needs.
        
        - Read requirements TXT file
        - Chunk text
        - Extract canonical semantic representation (JSON)
        - Normalize with stable IDs
        - Export to YAML and Prolog
        - Save to:
            - KOA_semantic_requirements_normalized.yml
            - KOA_semantic_requirements_normalized.pl
        """
        try:
            from .semantic_extraction import SemanticUnpackingAgent
        except (ImportError, AttributeError):
            from .stage_placeholders import SemanticUnpackingAgent
        - Chunk text
        - Extract canonical semantic representation (JSON)
        - Normalize with stable IDs
        - Export to YAML and Prolog
        - Save to:
            - KOA_semantic_requirements_normalized.yml
            - KOA_semantic_requirements_normalized.pl
        """
        from .semantic_extraction import SemanticUnpackingAgent
        
        print(f"\n📖 Reading requirements: {self.requirements_txt_file.name}")
        
        agent = SemanticUnpackingAgent(
            requirements_txt_path=str(self.requirements_txt_file),
            output_dir=str(self.output_dir),
            gemini_model=self.model,
            organization="BNDES",
            domain_name=self.config.domain,
            language_code=self.config.language
        )
        
    def stage6_semantic_ground(self) -> Dict[str, Any]:
        """
        Stage 6: Semantic Ground Bootstrapping - Build semantic bridge.
        
        - Load semantic requirements (Stage 5)
        - Load contract with UFO (Stage 4)
        - Perform lexical matching (tokens)
        - Generate bridge facts
        - Add normative layer (requirements, satisfaction, criticality)
        - Save to KOA_semantic_ground.pl
        """
        try:
            from .semantic_bridge import SemanticGroundBuilder
        except (ImportError, AttributeError):
            from .stage_placeholders import SemanticGroundBuilder
    def stage6_semantic_ground(self) -> Dict[str, Any]:
        """
        Stage 6: Semantic Ground Bootstrapping - Build semantic bridge.
        
        - Load semantic requirements (Stage 5)
        - Load contract with UFO (Stage 4)
        - Perform lexical matching (tokens)
        - Generate bridge facts
        - Add normative layer (requirements, satisfaction, criticality)
        - Save to KOA_semantic_ground.pl
        """
        from .semantic_bridge import SemanticGroundBuilder
        
        requirements_file = self.output_dir / "KOA_semantic_requirements_normalized.pl"
        
        # Use first UFO contract for ground
        contract_ufo = self.results["stage4_onboarding_ufo"][0]
        contract_file = Path(contract_ufo["output_file"])
        
        print(f"\n🌉 Building semantic bridge:")
        print(f"  - Requirements: {requirements_file.name}")
        print(f"  - Contract: {contract_file.name}")
        
        ground_file = self.output_dir / "KOA_semantic_ground.pl"
        
        builder = SemanticGroundBuilder(
            requirements_prolog_path=str(requirements_file),
            contract_prolog_path=str(contract_file),
            output_path=str(ground_file)
        )
        
        result = builder.build()
        
        print(f"✅ Semantic ground generated: {ground_file.name}")
        print(f"  - {result['num_bridges']} semantic bridges")
        print(f"  - {result['num_requirements']} requirements")
        print(f"  - {result['num_satisfied']} satisfied")
        
        return result
    
    def _derive_contract_id(self, contract_path: Path) -> str:
        """Derive a stable contract ID from file path"""
        stem = contract_path.stem.lower()
        # Extract OCS number if present: 076_2023, 134_2023, etc.
        m = re.search(r"(\d{3})_(\d{4})", stem)
        if m:
            return f"contract_ocs_{m.group(1)}_{m.group(2)}"
        # Fallback
        stem = re.sub(r"[^a-z0-9_]+", "_", stem).strip("_")
        return f"contract_{stem}"
    
    def _print_summary(self):
        """Print pipeline execution summary"""
        print("\n📊 Pipeline Summary:")
        print(f"  Stage 1 (Onboarding): {len(self.results['stage1_onboarding'])} contracts")
        print(f"  Stage 2 (Bootstrap): {'✅' if self.results['stage2_bootstrap'] else '❌'}")
        print(f"  Stage 3 (Bootstrap Onboarding): {len(self.results['stage3_onboarding_bootstrap'])} contracts")
        print(f"  Stage 4 (UFO Onboarding): {len(self.results['stage4_onboarding_ufo'])} contracts")
        print(f"  Stage 5 (Semantic Unpacking): {'✅' if self.results['stage5_semantic_unpacking'] else '❌'}")
        print(f"  Stage 6 (Semantic Ground): {'✅' if self.results['stage6_semantic_ground'] else '❌'}")


# Convenience function
def create_new_pipeline(**kwargs) -> KOANewPipeline:
    """
    Create a new KOA pipeline with given configuration.
    
    Example:
        pipeline = create_new_pipeline(
            contracts_txt_dir="./data/contratos",
            output_dir="./data/modelos",
            requirements_txt_file="./data/KOA_user_information_needs.txt",
            ufo_ontology_file="./data/modelos/UFO_Service_Contract_Ontology_v2.pl",
            gemini_api_key=os.getenv("GOOGLE_API_KEY")
        )
        results = pipeline.run_full_pipeline()
    """
    return KOANewPipeline(**kwargs)
