"""Generic pipeline primitives for Eric Leao v2."""

from app.workflows.pipeline.box import (
    AnswerOptions,
    BootstrapOptions,
    OnboardingOptions,
    PipelineBox,
    PipelineReferences,
    PipelineStageState,
)
from app.workflows.pipeline.job import PipelineJob
from app.workflows.pipeline.pipeline import Pipeline
from app.workflows.pipeline.runner import PipelineRunContext, PipelineRunner, PipelineRunResult

__all__ = [
    "AnswerOptions",
    "BootstrapOptions",
    "OnboardingOptions",
    "Pipeline",
    "PipelineBox",
    "PipelineJob",
    "PipelineReferences",
    "PipelineRunContext",
    "PipelineRunResult",
    "PipelineRunner",
    "PipelineStageState",
]
