from __future__ import annotations

import logging
from collections.abc import Callable

from koa.features.answer_enhancer import llm_log
from koa.workflows.pipeline.box import PipelineBox
from koa.workflows.pipeline.job import PipelineJob
from koa.workflows.pipeline.metadata import JobMetadata


logger = logging.getLogger(__name__)


class Pipeline:
    """Generic sequential executor for v2 jobs."""

    def __init__(self, jobs: list[PipelineJob], name: str = "pipeline") -> None:
        self.jobs = jobs
        self.name = name

    def schedule(self) -> list[JobMetadata]:
        """Return the ordered list of job metadata for this pipeline.

        Used by the orchestrator to persist a per-run snapshot and by the
        ``/schedule`` API the frontend reads to render the stepper. Order
        matches execution order — the same source of truth.
        """
        return [job.metadata() for job in self.jobs]

    def run(
        self,
        box: PipelineBox,
        *,
        on_job_start: Callable[[str], None] | None = None,
        on_job_skipped: Callable[[str], None] | None = None,
        should_continue_after: Callable[[str, PipelineBox], bool] | None = None,
    ) -> PipelineBox:
        """Execute jobs sequentially.

        ``should_continue_after(stage_name, box)`` is called after every executed
        job; when it returns False, the pipeline stops without raising. This lets
        callers pause the pipeline at known checkpoints (e.g. KOA's clarification
        cycle).
        """

        skipped_jobs = box.skipped_jobs
        for job in self.jobs:
            if job.validate(box):
                if on_job_start is not None:
                    try:
                        on_job_start(job.job_name)
                    except Exception:
                        pass
                if box.run_artifact_dir is not None:
                    llm_log.set_context(box.run_artifact_dir, job.job_name)
                box = job.execute(box)
                llm_log.clear_context()
                if should_continue_after is not None:
                    try:
                        if not should_continue_after(job.job_name, box):
                            return box
                    except Exception:
                        pass
                continue
            skipped_jobs.append(job.job_name)
            if on_job_skipped is not None:
                try:
                    on_job_skipped(job.job_name)
                except Exception:
                    pass
            logger.warning("Skipping v2 job %s: validate() returned False.", job.job_name)
        return box
