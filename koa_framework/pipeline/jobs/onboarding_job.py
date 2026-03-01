"""Initial Onboarding — documents → Prolog base models via LLM.

Accepts a ``DocumentSource`` to fetch documents from any backend
(files, Neo4j, CSV, API, etc.).  Falls back to file-based processing
when no ``DocumentSource`` is provided (backward compatibility).

Multi-part generation is handled via ``OntologyGenerationAgent``.
All orchestration (resume, progress, pacing) is inherited from
``RecordProcessingJob``.

Usage with DocumentSource (recommended)::

    source = Neo4jDocumentSource(driver, prompt_manager)
    job = OnboardingJob(llm_model, document_source=source)

Usage without DocumentSource (file-based, legacy)::

    job = OnboardingJob(llm_model)
    # box.input_dir must point to a directory with .txt files
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.document_source import DocumentSource
from koa_framework.pipeline.jobs.record_processing_job import RecordProcessingJob
from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent

logger = logging.getLogger(__name__)


class OnboardingJob(RecordProcessingJob):
    """Generate Prolog base models from documents via LLM.

    When a ``DocumentSource`` is injected, documents come from that source
    (e.g. Neo4j records, CSV rows, API results).  The source also provides
    prompt building and context extraction.

    When no source is injected, falls back to reading ``box.artifacts["records"]``
    (must be pre-populated by the caller).

    Parameters
    ----------
    llm_model
        Any object with ``.generate_content(prompt) → response``.
    document_source : DocumentSource | None
        Injected document provider.  If None, records must be in
        ``box.artifacts["records"]``.
    max_continuation_calls : int
        Max multi-part continuation rounds for the agent.
    sleep_between, retry_max, retry_backoff, resume
        Inherited from ``RecordProcessingJob``.
    """

    _stage_name = "Onboarding"
    _file_suffix = ".pl"
    _label_prefix = "S1"
    _output_subdir_name = "onboarding"

    def __init__(
        self,
        llm_model,
        *,
        document_source: Optional[DocumentSource] = None,
        sleep_between: float = 1.0,
        retry_max: int = 3,
        retry_backoff: float = 30.0,
        resume: bool = True,
        max_continuation_calls: int = 3,
    ):
        super().__init__(
            llm_model,
            sleep_between=sleep_between,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
            resume=resume,
        )
        self._source = document_source
        self._max_continuation_calls = max_continuation_calls

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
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
        """Multi-part generation via OntologyGenerationAgent.

        Escapes literal braces in the rendered prompt before passing
        to the agent's format-based template system.
        """
        safe_prompt = prompt.replace("{", "{{").replace("}", "}}")
        template = safe_prompt + "\n{content}{continue_marker}"
        return OntologyGenerationAgent.generate_from_content(
            content="",
            llm_model=self.llm_model,
            prompt_template=template,
            max_continuation_calls=self._max_continuation_calls,
        )
