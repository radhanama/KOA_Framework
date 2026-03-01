"""Bootstrap-Guided Onboarding — re-onboarding with frozen TBox schema guidance.

Accepts a ``DocumentSource`` to fetch documents from any backend.
Falls back to reading ``box.artifacts["records"]`` when no source is provided.

Multi-part generation is handled via ``ModelGenerationAgent``.
All orchestration (resume, progress, pacing) is inherited from
``RecordProcessingJob``.

Usage with DocumentSource (recommended)::

    source = Neo4jGuidedDocumentSource(driver, prompt_manager, bootstrap_path)
    job = BootstrapGuidedOnboardingJob(llm_model, document_source=source)

Usage without DocumentSource::

    job = BootstrapGuidedOnboardingJob(llm_model)
    # box.artifacts["records"] must be pre-populated
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.document_source import DocumentSource
from koa_framework.pipeline.jobs.record_processing_job import RecordProcessingJob
from koa_framework.pipelines.guided_onboarding import ModelGenerationAgent

logger = logging.getLogger(__name__)

MAX_ABSTRACT_CHARS = 4000


class BootstrapGuidedOnboardingJob(RecordProcessingJob):
    """Re-onboarding documents with TBox schema guidance.

    When a ``DocumentSource`` is injected, documents come from that source.
    The source also provides prompt building (which should include bootstrap
    context), context extraction, and result storage.

    When no source is injected, reads from ``box.artifacts["records"]`` and
    uses a minimal prompt from the record's content.

    Parameters
    ----------
    llm_model
        Any object with ``.generate_content(prompt) → response``.
    document_source : DocumentSource | None
        Injected document provider.
    max_parts : int
        Max multi-part generation rounds.
    sleep_between, retry_max, retry_backoff, resume
        Inherited from ``RecordProcessingJob``.
    """

    _stage_name = "Guided Onboarding"
    _file_suffix = "_guided.pl"
    _label_prefix = "G"
    _output_subdir_name = "guided"

    def __init__(
        self,
        llm_model,
        *,
        document_source: Optional[DocumentSource] = None,
        sleep_between: float = 1.0,
        retry_max: int = 3,
        retry_backoff: float = 30.0,
        resume: bool = True,
        max_parts: int = 2,
    ):
        super().__init__(
            llm_model,
            sleep_between=sleep_between,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
            resume=resume,
        )
        self._source = document_source
        self._max_parts = max_parts

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        # Always check bootstrap
        if not box.artifacts.get("bootstrap_completed"):
            logger.warning(f"{self._stage_name}: bootstrap not completed")
            return False
        bootstrap_path = getattr(box, "ontology_bootstrap_file", None)
        if not bootstrap_path or not Path(bootstrap_path).is_file():
            logger.warning(f"{self._stage_name}: bootstrap file missing")
            return False

        if self._source:
            return self._source.validate(box)
        return super().validate(box)

    def execute(self, box: Box) -> Box:
        if self._source:
            documents = self._source.fetch_documents(box)
            if not documents:
                logger.warning(f"{self._stage_name}: source returned no documents")
                return box
            box.artifacts["records"] = documents

        return super().execute(box)

    # ── RecordProcessingJob hooks ────────────────────────────────────────

    def _pre_execute(self, box: Box) -> Dict[str, Any]:
        if self._source:
            return self._source.get_context(box)
        return {}

    def _build_prompt(self, record: Dict[str, Any], **context) -> str:
        if self._source:
            return self._source.build_prompt(record, **context)
        return record.get("content", "")

    def _post_execute(self, box, results, output_subdir):
        if self._source:
            return self._source.store_results(box, results, str(output_subdir))
        return super()._post_execute(box, results, output_subdir)

    def _output_filename(self, record: Dict[str, Any]) -> str:
        if self._source:
            return self._source.output_filename(record, self._file_suffix)
        return super()._output_filename(record)

    def _call_llm(self, prompt: str, record: Dict[str, Any], **context) -> str:
        """Multi-part generation via ModelGenerationAgent.

        The rendered prompt is passed as ``bootstrap`` (schema guidance);
        ``content`` carries the document's abstract/content.
        """
        abstract = (record.get("abstract") or record.get("content") or "")[:MAX_ABSTRACT_CHARS]
        return ModelGenerationAgent.generate_from_content(
            content=abstract,
            bootstrap=prompt,
            llm_model=self.llm_model,
            example="",
            max_parts=self._max_parts,
            sleep_seconds=0,
        )
