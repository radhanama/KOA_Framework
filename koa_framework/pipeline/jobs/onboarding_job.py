"""Initial Onboarding — documents → Prolog base models via LLM.

Accepts a ``DocumentSource`` to fetch documents from any backend
(files, Neo4j, CSV, API, etc.).  Falls back to records in ``box.artifacts``
when no ``DocumentSource`` is provided.

Multi-part generation is handled via ``OntologyGenerationAgent``.
Orchestration (resume, progress, pacing) is delegated to
``RecordProcessor`` via composition — no intermediate base class.

Usage with DocumentSource (recommended)::

    source = Neo4jDocumentSource(driver, prompt_manager)
    job = OnboardingJob(llm_model, document_source=source)

Usage without DocumentSource::

    job = OnboardingJob(llm_model)
    # box.artifacts["records"] must be pre-populated
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.pipeline.document_source import DocumentSource
from koa_framework.pipeline.record_processor import RecordProcessor
from koa_framework.pipelines.gemini_onboarding import OntologyGenerationAgent

logger = logging.getLogger(__name__)


class OnboardingJob(Job):
    """Generate Prolog base models from documents via LLM.

    Orchestration is provided by a composed ``RecordProcessor`` instance,
    not by inheritance.  This keeps the class hierarchy flat
    (``Job → OnboardingJob``) and the job focused on its own concern:
    building prompts and delegating results to the document source.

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
        max_continuation_calls: int = 3,
    ):
        self.llm_model = llm_model
        self._source = document_source
        self._max_continuation_calls = max_continuation_calls

        self._processor = RecordProcessor(
            call_llm=self._call_llm,
            sleep_between=sleep_between,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
            resume=resume,
            stage_name="Onboarding",
            file_suffix=".pl",
            label_prefix="S1",
        )

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        if self._source:
            return self._source.validate(box)
        records = box.artifacts.get("records", [])
        if not records:
            logger.warning("Onboarding: no records in box")
            return False
        return True

    def execute(self, box: Box) -> Box:
        if self._source:
            documents = self._source.fetch_documents(box)
            if not documents:
                logger.warning("Onboarding: source returned no documents")
                return box
            box.artifacts["records"] = documents

        records = box.artifacts["records"]
        output_subdir = Path(box.output_dir) / "onboarding"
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
            return self._source.output_filename(record, ".pl")
        return f"KOA_{record['uid']}.pl"

    def _store_results(self, box: Box, results, output_subdir: Path) -> Box:
        if self._source:
            return self._source.store_results(box, results, str(output_subdir))
        box.artifacts["onboarding_results"] = results
        box.artifacts["onboarding_models"] = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts["onboarding_dir"] = str(output_subdir)
        box.artifacts["onboarding_completed"] = True
        return box

    # ── LLM call (injected into RecordProcessor) ─────────────────────────

    def _call_llm(self, prompt: str, record: Dict[str, Any]) -> str:
        """Multi-part generation via OntologyGenerationAgent."""
        safe_prompt = prompt.replace("{", "{{").replace("}", "}}")
        template = safe_prompt + "\n{content}{continue_marker}"
        return OntologyGenerationAgent.generate_from_content(
            content="",
            llm_model=self.llm_model,
            prompt_template=template,
            max_continuation_calls=self._max_continuation_calls,
        )
