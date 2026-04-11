"""Initial Onboarding — documents → Prolog base models via LLM.

Accepts a ``DocumentSource`` to fetch documents from any backend
(files, Neo4j, CSV, API, etc.).  Falls back to records in ``box.artifacts``
when no ``DocumentSource`` is provided.

Multi-part generation is handled via ``OntologyGenerationAgent``.
Orchestration (resume, progress, pacing) is delegated to
``RecordProcessor`` via composition — no intermediate base class.

Usage with DocumentSource (recommended)::

    source = Neo4jDocumentSource(driver, prompt_manager)
    job = OnboardingJob(document_source=source)
    # box.llm_model must be set

Usage without DocumentSource::

    job = OnboardingJob()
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

    Configuration (read from Box at runtime)
    -----------------------------------------
    Required:
        - box.llm_model: LLM instance with .generate_content(prompt) → response
    
    Optional (via box.artifacts):
        - document_source: DocumentSource instance (can also pass to constructor)
        - sleep_between: float (default 1.0)
        - retry_max: int (default 3)
        - retry_backoff: float (default 30.0)
        - resume: bool (default True)
        - max_continuation_calls: int (default 3)
        - stage_name: str (default "Onboarding")
        - file_suffix: str (default ".pl")
        - label_prefix: str (default "S1")

    Parameters
    ----------
    document_source : DocumentSource | None
        Injected document provider.  If None, will try to read from Box.
        If still None, records must be in ``box.artifacts["records"]``.
    """

    def __init__(self, document_source: Optional[DocumentSource] = None):
        """Initialize OnboardingJob.
        
        Args:
            document_source: Optional document source strategy
        """
        self._source = document_source
        self._processor = None  # Lazy init in execute() to read Box config
        self._runtime_source: Optional[DocumentSource] = None

    def _resolve_source(self, box: Box) -> Optional[DocumentSource]:
        """Resolve source from constructor or Box artifacts."""
        return self._source or box.artifacts.get("document_source")

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        source = self._resolve_source(box)
        if source:
            return source.validate(box)
        records = box.artifacts.get("records", [])
        if not records:
            logger.warning("Onboarding: no records in box")
            return False
        return True

    def execute(self, box: Box) -> Box:
        # Lazy init processor with Box config
        if self._processor is None:
            stage_name = box.artifacts.get("stage_name", "Onboarding")
            file_suffix = box.artifacts.get("file_suffix", ".pl")
            label_prefix = box.artifacts.get("label_prefix", "O")
            self._processor = RecordProcessor(
                call_llm=lambda prompt, record: self._call_llm(prompt, record, box),
                sleep_between=box.artifacts.get("sleep_between", 1.0),
                retry_max=box.artifacts.get("retry_max", 3), 
                retry_backoff=box.artifacts.get("retry_backoff", 30.0),
                resume=box.artifacts.get("resume", True),
                stage_name=stage_name,
                file_suffix=file_suffix,
                label_prefix=label_prefix,
            )

        source = self._resolve_source(box)
        self._runtime_source = source
        try:
            if source:
                documents = source.fetch_documents(box)
                if not documents:
                    logger.warning("Onboarding: source returned no documents")
                    return box
                box.artifacts["records"] = documents

            records = box.artifacts["records"]
            output_subdir = Path(box.output_dir) / "onboarding"
            context = source.get_context(box) if source else {}
            if source:
                context = {"document_source": source, **context}

            results = self._processor.run(
                records,
                output_subdir,
                build_prompt=self._build_prompt,
                output_filename=self._output_filename,
                context=context,
            )

            return self._store_results(box, results, output_subdir)
        finally:
            self._runtime_source = None

    # ── Prompt / filename builders ───────────────────────────────────────

    def _build_prompt(self, record: Dict[str, Any], **context) -> str:
        source = self._source or self._runtime_source or context.get("document_source")
        if source:
            return source.build_prompt(record, **context)
        return record.get("content", "")

    def _output_filename(self, record: Dict[str, Any]) -> str:
        source = self._source or self._runtime_source
        if source:
            return source.output_filename(record, ".pl")
        return f"KOA_{record['uid']}.pl"

    def _store_results(self, box: Box, results, output_subdir: Path) -> Box:
        source = self._source or self._runtime_source
        if source:
            return source.store_results(box, results, str(output_subdir))
        box.artifacts["onboarding_results"] = results
        box.artifacts["onboarding_models"] = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts["onboarding_dir"] = str(output_subdir)
        box.artifacts["onboarding_completed"] = True
        return box

    # ── LLM call (injected into RecordProcessor) ─────────────────────────

    def _call_llm(self, prompt: str, record: Dict[str, Any], box: Box) -> str:
        """Multi-part generation via OntologyGenerationAgent."""
        max_continuation_calls = box.artifacts.get("max_continuation_calls", 3)
        safe_prompt = prompt.replace("{", "{{").replace("}", "}}")
        template = safe_prompt + "\n{content}{continue_marker}"
        return OntologyGenerationAgent.generate_from_content(
            content="",
            llm_model=box.llm_model,
            prompt_template=template,
            max_continuation_calls=max_continuation_calls,
        )
