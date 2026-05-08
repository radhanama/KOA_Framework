import logging
from .box import Box
from .job import Job
from typing import List

logger = logging.getLogger(__name__)


class Pipeline:
    """Executes a sequence of Jobs, passing a Box between them.

    When a job's ``validate()`` returns False the job is skipped and the
    reason is recorded in ``box.artifacts["skipped_jobs"]`` so callers
    can inspect what was bypassed.
    """

    def __init__(self, jobs: List[Job]):
        self.jobs = jobs

    def run(self, box: Box) -> Box:
        """Run all jobs in order; skip jobs that fail validation.

        :param box: The initial data box.
        :return: The final data box.
        """
        skipped: list = box.artifacts.setdefault("skipped_jobs", [])
        for job in self.jobs:
            job_name = job.__class__.__name__
            if job.validate(box):
                box = job.execute(box)
            else:
                skipped.append(job_name)
                logger.warning(
                    "Skipping job %s: validate() returned False.",
                    job_name,
                )
        return box
