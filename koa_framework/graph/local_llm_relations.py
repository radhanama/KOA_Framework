"""Legacy discover function wrapper delegating to `UnifiedEnricher`.

To avoid duplicating discovery logic we expose the original
`create_local_llm_discover_function` API but delegate the implementation to
`UnifiedEnricher.create_discover_function()`.
"""

from typing import Optional, Callable, List, Dict, Any

from .unified_enricher import UnifiedEnricher


def create_local_llm_discover_function(
    model_name: Optional[str] = None,
    force_cpu: Optional[bool] = None,
    use_ollama: Optional[bool] = None
) -> Callable[[List[str], Optional[str]], List[Dict[str, Any]]]:
    """Return a discover function compatible with SemanticGraphBuilder.

    The original signature is preserved; when model parameters are provided
    we set them on the `UnifiedEnricher` instance for compatibility.
    """
    ue = UnifiedEnricher()

    # If caller provided model details, apply lightly to the enricher instance.
    if model_name is not None:
        try:
            ue.model_name = model_name
        except Exception:
            pass
    if force_cpu is not None:
        try:
            ue.force_cpu = force_cpu
        except Exception:
            pass
    if use_ollama is not None:
        try:
            ue.use_ollama = use_ollama
        except Exception:
            pass

    return ue.create_discover_function()
