"""Abstract document source — produces records and per-source context for
onboarding-style jobs. Concrete implementations (e.g. QuemPUC's
``AcademicOnboardingSource``) inject domain data into the pipeline.
"""
from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from typing import Any

from koa.workflows.pipeline.box import PipelineBox


class DocumentSource(ABC):
    """Yields documents and renders per-document prompts for an onboarding job."""

    @abstractmethod
    def fetch_documents(self, box: PipelineBox) -> list[dict[str, Any]]:
        """Return the records this source provides for the given box."""

    def get_context(self, box: PipelineBox) -> dict[str, Any]:
        """Return per-source context dict (passed as kwargs to ``build_prompt``)."""
        return {}

    def build_prompt(self, document: dict[str, Any], **context: Any) -> str:
        """Render the LLM prompt for a single document."""
        raise NotImplementedError

    # -- incremental ingestion -------------------------------------------------
    # A source that is re-read periodically (tickets, pull requests, documents) only
    # needs to re-onboard what changed. These hooks give every source the same
    # version guard: an id and a signature per document, and a selection of the
    # documents whose signature differs from what was already onboarded.

    def document_id(self, document: dict[str, Any]) -> str:
        """Stable identifier of a document. Default: its ``id`` field."""
        return str(document["id"])

    def signature(self, document: dict[str, Any]) -> str:
        """Fingerprint of the content that matters for extraction.

        When it changes, the document is onboarded again; when it does not, an
        incremental run skips it. Default: SHA-1 of the document serialised with
        sorted keys. Override to ignore volatile fields (timestamps, view counts).
        """
        payload = json.dumps(document, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]

    def select_changed(
        self, documents: Iterable[dict[str, Any]], known: Mapping[str, str]
    ) -> list[dict[str, Any]]:
        """Version guard: keep the documents that are new or whose signature differs.

        ``known`` maps ``document_id`` to the signature recorded when the document
        was last onboarded.
        """
        return [doc for doc in documents if known.get(self.document_id(doc)) != self.signature(doc)]
