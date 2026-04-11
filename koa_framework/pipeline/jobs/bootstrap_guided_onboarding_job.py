"""Bootstrap-Guided Onboarding — re-onboarding with frozen TBox schema guidance.

Accepts a ``DocumentSource`` to fetch documents from any backend.
Falls back to reading ``box.artifacts["records"]`` when no source is provided.

Multi-part generation is handled via ``ModelGenerationAgent``.
Orchestration (resume, progress, pacing) is delegated to
``RecordProcessor`` via composition — no intermediate base class.

Usage with DocumentSource (recommended)::

    source = Neo4jGuidedDocumentSource(driver, prompt_manager, bootstrap_path)
    job = BootstrapGuidedOnboardingJob(document_source=source)
    # box.llm_model must be set

Usage without DocumentSource::

    job = BootstrapGuidedOnboardingJob()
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

    Configuration (read from Box at runtime)
    -----------------------------------------
    Required:
        - box.llm_model: LLM instance with .generate_content(prompt) → response
    
    Optional (via box.artifacts):
        - document_source: DocumentSource instance
        - sleep_between: float (default 1.0)
        - retry_max: int (default 3)
        - retry_backoff: float (default 30.0)
        - resume: bool (default True)
        - max_parts: int (default 2)
        - stage_name: str (default "Guided Onboarding")
        - file_suffix: str (default "_guided.pl")
        - label_prefix: str (default "G")
        - max_abstract_chars: int (default 4000)

    Parameters
    ----------
    document_source : DocumentSource | None
        Injected document provider. Can also come from Box.
    """

    def __init__(self, document_source: Optional[DocumentSource] = None):
        """Initialize BootstrapGuidedOnboardingJob.
        
        Args:
            document_source: Optional document source strategy
        """
        self._source = document_source
        self._processor = None  # Lazy init in execute()
        self._runtime_source: Optional[DocumentSource] = None

    def _resolve_source(self, box: Box) -> Optional[DocumentSource]:
        """Resolve guided source from constructor or Box artifacts."""
        return (
            self._source
            or box.artifacts.get("guided_document_source")
            or box.artifacts.get("document_source")
        )

    # ── Job interface ────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        # Check LLM model
        if not hasattr(box, 'llm_model') or box.llm_model is None:
            logger.error("BootstrapGuidedOnboardingJob: box.llm_model is required")
            return False
        
        # Check bootstrap
        if not box.artifacts.get("bootstrap_completed"):
            logger.warning("Guided Onboarding: bootstrap not completed")
            return False
        bootstrap_path = getattr(box, "ontology_bootstrap_file", None)
        if not bootstrap_path or not Path(bootstrap_path).is_file():
            logger.warning("Guided Onboarding: bootstrap file missing")
            return False
        
        # Check source/records
        source = self._resolve_source(box)
        if source:
            return source.validate(box)
        records = box.artifacts.get("records", [])
        if not records:
            logger.warning("Guided Onboarding: no records in box")
            return False
        return True

    def execute(self, box: Box) -> Box:
        # Lazy init processor with Box configuration
        if self._processor is None:
            self._init_processor(box)

        source = self._resolve_source(box)
        self._runtime_source = source
        try:
            # Fetch documents if source provided
            if source:
                documents = source.fetch_documents(box)
                if not documents:
                    logger.warning("Guided Onboarding: source returned no documents")
                    return box
                box.artifacts["records"] = documents

            records = box.artifacts["records"]
            output_subdir = Path(box.output_dir) / "guided"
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

    
    def _init_processor(self, box: Box):
        """Initialize processor with configuration from Box."""
        sleep_between = box.artifacts.get("sleep_between", 1.0)
        retry_max = box.artifacts.get("retry_max", 3)
        retry_backoff = box.artifacts.get("retry_backoff", 30.0)
        resume = box.artifacts.get("resume", True)
        stage_name = box.artifacts.get("stage_name", "Guided Onboarding")
        file_suffix = box.artifacts.get("file_suffix", "_guided.pl")
        label_prefix = box.artifacts.get("label_prefix", "G")
        
        # Create wrapper that injects box into _call_llm
        def call_llm_wrapper(prompt: str, record: Dict[str, Any]) -> str:
            return self._call_llm(prompt, record, box)
        
        self._processor = RecordProcessor(
            call_llm=call_llm_wrapper,
            sleep_between=sleep_between,
            retry_max=retry_max,
            retry_backoff=retry_backoff,
            resume=resume,
            stage_name=stage_name,
            file_suffix=file_suffix,
            label_prefix=label_prefix,
        )

    # ── Prompt / filename builders ───────────────────────────────────────

    def _build_prompt(self, record: Dict[str, Any], **context) -> str:
        source = self._source or self._runtime_source or context.get("document_source")
        if source:
            return source.build_prompt(record, **context)
        return record.get("content", "")

    def _output_filename(self, record: Dict[str, Any]) -> str:
        source = self._source or self._runtime_source
        if source:
            return source.output_filename(record, "_guided.pl")
        return f"KOA_{record['uid']}_guided.pl"

    def _store_results(self, box: Box, results, output_subdir: Path) -> Box:
        source = self._source or self._runtime_source
        if source:
            return source.store_results(box, results, str(output_subdir))
        box.artifacts["guided_results"] = results
        box.artifacts["guided_models"] = [
            r["output_file"] for r in results if "error" not in r
        ]
        box.artifacts["guided_dir"] = str(output_subdir)
        box.artifacts["guided_completed"] = True
        return box

    # ── LLM call (injected into RecordProcessor) ─────────────────────────

    def _call_llm(self, prompt: str, record: Dict[str, Any], box: Box) -> str:
        """Multi-part generation via ModelGenerationAgent."""
        max_abstract_chars = box.artifacts.get("max_abstract_chars", MAX_ABSTRACT_CHARS)
        max_parts = box.artifacts.get("max_parts", 2)
        abstract = (record.get("abstract") or record.get("content") or "")[:max_abstract_chars]
        return ModelGenerationAgent.generate_from_content(
            content=abstract,
            bootstrap=prompt,
            llm_model=box.llm_model,
            example="",
            max_parts=max_parts,
            sleep_seconds=0,
        )
