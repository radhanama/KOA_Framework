"""Generic, case-agnostic job metadata.

Every :class:`PipelineJob` exposes a :class:`JobMetadata` describing the job
for the frontend (stepper, ordering, labels, role). Cases declare jobs and
the orchestrator persists the ordered metadata when a run starts, so the
frontend can render the pipeline without hard-coding stage names, order, or
labels.

Keep this strictly UI-agnostic in spirit: the fields are display hints
(``label``, ``summary``, ``role``, ``view_kind``); they say *what* to show
but not *how*. Frontends map ``view_kind`` to a renderer registry.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


JobRole = Literal["primary", "formal", "interactive"]


class JobMetadata(BaseModel):
    """Per-job display metadata exposed to the frontend."""

    @model_validator(mode="after")
    def _default_view_kind(self) -> "JobMetadata":
        """Default ``view_kind`` to the slug so the frontend never gets an empty key."""
        if not self.view_kind:
            object.__setattr__(self, "view_kind", self.slug)
        return self

    slug: str = Field(
        description=(
            "Stable identifier (matches ``PipelineJob.job_name``). The frontend "
            "uses this as the renderer registry key and route segment."
        )
    )
    label: str = Field(
        description="Short human label shown in the stepper (e.g. 'User intent')."
    )
    summary: str = Field(
        default="",
        description="One-sentence description shown next to the label.",
    )
    role: JobRole = Field(
        default="primary",
        description=(
            "Coarse-grained role of the stage. The frontend can colour-code "
            "or group by role (primary = pipeline core, formal = formal "
            "grounding/decision, interactive = human-in-the-loop)."
        ),
    )
    view_kind: str = Field(
        default="",
        description=(
            "Renderer kind. Defaults to the slug. Multiple jobs can share a "
            "kind when they reuse the same screen (e.g. clarification cycle "
            "sharing the semantic-ground view)."
        ),
    )
    pauses_pipeline: bool = Field(
        default=False,
        description=(
            "True when the orchestrator may pause after this stage waiting "
            "for the user (e.g. clarification cycle)."
        ),
    )
    automated: bool = Field(
        default=True,
        description="False when this stage requires user input to advance.",
    )


__all__ = ["JobMetadata", "JobRole"]
