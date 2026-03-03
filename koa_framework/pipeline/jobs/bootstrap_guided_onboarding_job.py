"""Bootstrap-Guided Onboarding — re-onboarding with frozen TBox schema guidance.

Accepts a ``DocumentSource`` to fetch documents from any backend.
Falls back to reading ``box.artifacts["records"]`` when no source is provided.

Multi-part generation is handled via ``ModelGenerationAgent``.
Orchestration (resume, progress, pacing) is delegated to
``RecordProcessor`` via composition — no intermediate base class.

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

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.pipeline.document_source import DocumentSource
from koa_framework.pipeline.record_processor import RecordProcessor
from koa_framework.pipelines.guided_onboarding import ModelGenerationAgent

logger = logging.getLogger(__name__)

MAX_ABSTRACT_CHARS = 4000


class BootstrapGuidedOnboardingJob(Job):
    """Re-onboarding documents with TBox schema guidance.

    Orchestration is provided by a composed ``RecordProcessor`` instance,
    not by inheritance.  This keeps the class hierarchy flat
    (``Job → BootstrapGuidedOnboardingJob``).

    When a ``DocumentSource`` is injected, documents come from that source.
    The source also provides prompt building, context extraction, and result
    storage.

    When no source is injected, reads from ``box.artifacts["records"]`` and
    uses a minimal prompt from the record's content.

    Parameters
    ----------
    llm_model
        Any object with ``.generate_content(prompt) → response.text``.
    document_source : DocumentSource | None
        Injected document provider.
    max_parts : int
        Max multi-part generation rounds.
    sleep_between, retry_max, retry_backoff, resume
        Forwarded to the internal ``RecordProcessor``.
    """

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
        self.llm_model = llm_model
        self._source = document_source
        self._max_parts = max_parts

        self._processor = RecordProcessor(
            call_llm=self._call_llm,
            sleep_between=sleep_between,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
            resume=resume,
            stage_name="Guided Onboarding",
            file_suffix="_guided.pl",
            label_prefix="G",
        )

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        if not box.artifacts.get("bootstrap_completed"):
            logger.warning("Guided Onboarding: bootstrap not completed")
            return False
        bootstrap_path = getattr(box, "ontology_bootstrap_file", None)
        if not bootstrap_path or not Path(bootstrap_path).is_file():
            logger.warning("Guided Onboarding: bootstrap file missing")
            return False
        if self._source:
            return self._source.validate(box)
        records = box.artifacts.get("records", [])
        if not records:
            logger.warning("Guided Onboarding: no records in box")
            return False
        return True

    def execute(self, box: Box) -> Box:
        if self._source:
            documents = self._source.fetch_documents(box)
            if not documents:
                logger.warning("Guided Onboarding: source returned no documents")
                return box
            box.artifacts["records"] = documents

        records = box.artifacts["records"]
        output_subdir = Path(box.output_dir) / "guided"
        context = self._source.get_context(box) if self._source else {}

        results = self._processor.run(
            records,
            output_subdir,
            build_prompt=self._build_prompt,
            output_filename=self._output_filename,
            context=context,
        )

        return self._store_results(box, results, output_subdir)

    # ── Prompt / filename builders ───────────────────────────────────────

    def _build_prompt(self, record: Dict[str, Any], **context) -> str:
        if self._source:
            return self._source.build_prompt(record, **context)
        return record.get("content", "")

    def _output_filename(self, record: Dict[str, Any]) -> str:
        if self._source:
            return self._source.output_filename(record, "_guided.pl")
        return f"KOA_{record['uid']}_guided.pl"

    def _store_results(self, box: Box, results, output_subdir: Path) -> Box:
        if self._source:
            return self._source.store_results(box, results, str(output_subdir))
        box.artifacts["guided_results"] = results
        box.artifacts["guided_models"] = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts["guided_dir"] = str(output_subdir)
        box.artifacts["guided_completed"] = True
        return box

    # ── LLM call (injected into RecordProcessor) ─────────────────────────

    def _call_llm(self, prompt: str, record: Dict[str, Any]) -> str:
        """Multi-part generation via ModelGenerationAgent."""
        abstract = (record.get("abstract") or record.get("content") or "")[:MAX_ABSTRACT_CHARS]
        return ModelGenerationAgent.generate_from_content(
            content=abstract,
            bootstrap=prompt,
            llm_model=self.llm_model,
            example="",
            max_parts=self._max_parts,
            sleep_seconds=0,
        )
