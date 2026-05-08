from __future__ import annotations

import logging

from app.workflows.pipeline.box import PipelineBox
from app.workflows.pipeline.job import PipelineJob


logger = logging.getLogger(__name__)


class Pipeline:
    """Generic sequential executor for v2 jobs."""

    def __init__(self, jobs: list[PipelineJob], name: str = "pipeline") -> None:
        self.jobs = jobs
        self.name = name

    def run(self, box: PipelineBox) -> PipelineBox:
        skipped_jobs = box.skipped_jobs
        for job in self.jobs:
            if job.validate(box):
                box = job.execute(box)
                continue
            skipped_jobs.append(job.job_name)
            logger.warning("Skipping v2 job %s: validate() returned False.", job.job_name)
        return box
