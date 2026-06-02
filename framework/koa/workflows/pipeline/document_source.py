"""Abstract document source — produces records and per-source context for
onboarding-style jobs. Concrete implementations (e.g. QuemPUC's
``AcademicOnboardingSource``) inject domain data into the pipeline.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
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
