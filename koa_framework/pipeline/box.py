from dataclasses import dataclass, field
from typing import Any, Dict

@dataclass
class Box:
    """
    A data class to hold and pass data between pipeline jobs.
    Jobs can set arbitrary attributes on the box at runtime.
    
    Standard fields:
        - input_dir: Input directory with source files
        - output_dir: Output directory for generated files
        - ufo_ontology_file: Path to UFO ontology base
        - ontology_bootstrap_file: Bootstrap ontology file path
        - semantic_requirements_file: Semantic requirements YAML path
        - semantic_bridge_file: Semantic bridge file path
        - competency_questions_file: Competency questions text file path
        - artifacts: Flexible dict for passing data between stages
    """
    # Input/Output paths
    input_dir: str = None
    output_dir: str = None
    ufo_ontology_file: str = None
    
    # Generated file paths (set by jobs during execution)
    ontology_bootstrap_file: str = None
    semantic_requirements_file: str = None
    semantic_bridge_file: str = None
    competency_questions_file: str = None
    
    # Artifacts storage (flexible dict for any stage results)
    artifacts: Dict[str, Any] = field(default_factory=dict)
