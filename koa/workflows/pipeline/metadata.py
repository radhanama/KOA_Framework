"""Generic, case-agnostic job metadata.

Every :class:`PipelineJob` exposes a :class:`JobMetadata` describing the job
for the frontend: a short label/summary for the stepper, and a richer
``description`` + ``inputs``/``outputs`` for the per-job detail panel ("what
this job does, what it consumes, what it produces"). Cases declare jobs and
the orchestrator persists the ordered metadata when a run starts, so the
frontend renders the pipeline without hard-coding stage names, order or labels.
"""
from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field


JobRole = Literal["primary", "formal", "interactive"]


class JobMetadata(BaseModel):
    """Per-job metadata exposed to the frontend (stepper + detail panel)."""

    slug: str = Field(
        description=(
            "Stable identifier (matches ``PipelineJob.job_name``). The frontend "
            "uses it as the route segment / detail key."
        )
    )
    label: str = Field(
        description="Short human label shown in the stepper (e.g. 'User intent')."
    )
    summary: str = Field(
        default="",
        description="One-sentence description shown next to the label in the stepper.",
    )
    description: str = Field(
        default="",
        description=(
            "Detailed explanation of what the job does, shown in the job detail "
            "panel. Falls back to ``summary`` when empty."
        ),
    )
    inputs: List[str] = Field(
        default_factory=list,
        description="What the job consumes (upstream artifacts, box data, user inputs).",
    )
    outputs: List[str] = Field(
        default_factory=list,
        description="What the job produces (artifacts / facts it writes for downstream jobs).",
    )
    role: JobRole = Field(
        default="primary",
        description=(
            "Coarse-grained role: primary = pipeline core, formal = formal "
            "grounding/decision, interactive = human-in-the-loop. Used for colour/grouping."
        ),
    )
    pauses_pipeline: bool = Field(
        default=False,
        description="True when the orchestrator may pause after this stage waiting for the user.",
    )
    automated: bool = Field(
        default=True,
        description="False when this stage requires user input to advance.",
    )


__all__ = ["JobMetadata", "JobRole"]
