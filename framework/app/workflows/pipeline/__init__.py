"""Generic pipeline primitives for Eric Leao v2.

Also exports ``Box``/``Job`` as direct aliases for ``PipelineBox``/``PipelineJob``
so domain code that follows the old short-name convention works without a
separate compatibility shim.
"""

from app.workflows.pipeline.box import (
    AnswerOptions,
    BootstrapOptions,
    OnboardingOptions,
    PipelineBox,
    PipelineReferences,
    PipelineStageState,
)
from app.workflows.pipeline.document_source import DocumentSource
from app.workflows.pipeline.job import PipelineJob
from app.workflows.pipeline.metadata import JobMetadata, JobRole
from app.workflows.pipeline.pipeline import Pipeline
from app.workflows.pipeline.prompt_cache import PromptCache
from app.workflows.pipeline.runner import PipelineRunContext, PipelineRunner, PipelineRunResult

# Short-name aliases for domain code.
Box = PipelineBox
Job = PipelineJob

__all__ = [
    "AnswerOptions",
    "BootstrapOptions",
    "Box",
    "DocumentSource",
    "Job",
    "JobMetadata",
    "JobRole",
    "OnboardingOptions",
    "Pipeline",
    "PipelineBox",
    "PipelineJob",
    "PipelineReferences",
    "PipelineRunContext",
    "PipelineRunResult",
    "PipelineRunner",
    "PromptCache",
    "PipelineStageState",
]
