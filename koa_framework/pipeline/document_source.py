"""Abstract document source for pipeline jobs.

Defines the interface for fetching documents to be processed by
onboarding/guided jobs.  Concrete implementations provide documents
from any backend (Neo4j, files, CSV, API, etc.) while the pipeline
jobs remain backend-agnostic.

Usage::

    class MySource(DocumentSource):
        def fetch_documents(self, box):
            return [{"uid": "1", "content": "...", "titulo": "..."}]

        def build_prompt(self, document, **context):
            return f"Process: {document['content']}"

    job = OnboardingJob(llm_model, document_source=MySource())
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Any, Optional

from koa_framework.pipeline.box import Box


class DocumentSource(ABC):
    """Abstract interface for document providers.

    A ``DocumentSource`` knows how to:

    1. **Fetch** documents from a backend → ``fetch_documents``
    2. **Build a prompt** for each document → ``build_prompt``
    3. **Provide context** shared across all documents → ``get_context``
    4. **Validate** that the source is ready → ``validate``
    5. **Store results** back into the Box → ``store_results``

    Each document is a plain dict with at least a ``"uid"`` key.
    Additional keys depend on the domain (e.g. ``titulo``, ``abstract``).
    """

    @abstractmethod
    def fetch_documents(self, box: Box) -> List[Dict[str, Any]]:
        """Return the list of documents to process.

        Each document is a dict with at least ``{"uid": str, ...}``.
        """
        ...

    @abstractmethod
    def build_prompt(self, document: Dict[str, Any], **context) -> str:
        """Build the full LLM prompt for a single document.

        Parameters
        ----------
        document : dict
            One item from ``fetch_documents()``.
        **context : dict
            Extra context from ``get_context()``.
        """
        ...

    def get_context(self, box: Box) -> Dict[str, Any]:
        """Return shared context passed to every ``build_prompt`` call.

        Override to pull ontology context, bootstrap text, VIVO mappings,
        etc. from the Box.  Default returns ``{}``.
        """
        return {}

    def validate(self, box: Box) -> bool:
        """Check that this source is ready to provide documents.

        Default: returns True if ``fetch_documents`` would return a
        non-empty list.  Override for cheaper validation.
        """
        return True

    def store_results(
        self,
        box: Box,
        results: List[Dict[str, Any]],
        output_dir: str,
    ) -> Box:
        """Store processing results back into the Box.

        Override to use domain-specific artifact keys.
        Default stores under ``onboarding_*`` keys.
        """
        box.artifacts["onboarding_results"] = results
        box.artifacts["onboarding_models"] = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts["onboarding_dir"] = output_dir
        box.artifacts["onboarding_completed"] = True
        return box

    def output_filename(self, document: Dict[str, Any], suffix: str = ".pl") -> str:
        """Return the output filename for a document.

        Default: ``KOA_<uid><suffix>``.
        """
        return f"KOA_{document['uid']}{suffix}"
