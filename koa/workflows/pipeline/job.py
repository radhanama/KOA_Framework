from __future__ import annotations

from abc import ABC, abstractmethod

from koa.workflows.pipeline.box import PipelineBox
from koa.workflows.pipeline.metadata import JobMetadata


class PipelineJob(ABC):
    """Base contract for v2 pipeline jobs."""

    job_name: str = ""

    #: Optional class-level metadata override. Subclasses can declare this to
    #: customise the label/summary/role shown by the frontend. When None,
    #: :meth:`metadata` falls back to a derived default.
    JOB_METADATA: JobMetadata | None = None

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

    def metadata(self) -> JobMetadata:
        """Return UI-facing metadata for this job (slug, label, role, …).

        Default: derived from ``job_name`` (slug + a title-cased label). Jobs
        with richer display needs override :attr:`JOB_METADATA` or this method.
        """
        if self.JOB_METADATA is not None:
            return self.JOB_METADATA.model_copy(update={"slug": self.job_name})
        return JobMetadata(
            slug=self.job_name,
            label=self.job_name.replace("_", " ").strip().capitalize(),
            view_kind=self.job_name,
        )

    @abstractmethod
    def execute(self, box: PipelineBox) -> PipelineBox:
        """Execute the job and return the updated box."""
