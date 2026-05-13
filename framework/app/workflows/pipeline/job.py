from __future__ import annotations

from abc import ABC, abstractmethod

from app.workflows.pipeline.box import PipelineBox


class PipelineJob(ABC):
    """Base contract for v2 pipeline jobs."""

    job_name: str = ""

    def __init__(self, job_name: str | None = None) -> None:
        if job_name:
            self.job_name = job_name
        elif not self.job_name:
            self.job_name = self.__class__.__name__

    def validate(self, box: PipelineBox) -> bool:
        """Return True when the job has enough input to execute.

        Default: permissive (always True). Subclasses override when they need
        to gate execution on the presence of specific artifacts.
        """
        return True

    @abstractmethod
    def execute(self, box: PipelineBox) -> PipelineBox:
        """Execute the job and return the updated box."""
