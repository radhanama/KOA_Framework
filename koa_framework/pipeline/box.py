from dataclasses import dataclass, field
from typing import Any, Dict

@dataclass
class Box:
    """
    A data class to hold and pass data between pipeline jobs.
    This box is persister-agnostic and does not assume any specific storage format.
    """
    ontology_bootstrap_file: str = None
    semantic_requirements_file: str = None
    semantic_bridge_file: str = None
    artifacts: Dict[str, Any] = field(default_factory=dict)
