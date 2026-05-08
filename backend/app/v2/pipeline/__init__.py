"""Generic pipeline primitives for Eric Leao v2."""

from app.v2.pipeline.box import (
    AnswerOptions,
    BootstrapOptions,
    OnboardingOptions,
    PipelineBox,
    PipelineReferences,
    PipelineStageState,
)
from app.v2.pipeline.job import PipelineJob
from app.v2.pipeline.pipeline import Pipeline
from app.v2.pipeline.runner import PipelineRunContext, PipelineRunner, PipelineRunResult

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
