"""Generic pipeline primitives for .

Also exports ``Box``/``Job`` as direct aliases for ``PipelineBox``/``PipelineJob``
so domain code that follows the old short-name convention works without a
separate compatibility shim.
"""

from koa.workflows.pipeline.box import (
    AnswerOptions,
    BootstrapOptions,
    OnboardingOptions,
    PipelineBox,
    PipelineReferences,
    PipelineStageState,
)
from koa.workflows.pipeline.document_source import DocumentSource
from koa.workflows.pipeline.job import PipelineJob
from koa.workflows.pipeline.metadata import JobMetadata, JobRole
from koa.workflows.pipeline.pipeline import Pipeline
from koa.workflows.pipeline.prompt_cache import PromptCache
from koa.workflows.pipeline.runner import PipelineRunContext, PipelineRunner, PipelineRunResult
from koa.workflows.pipeline.state import PipelineState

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
    "PipelineState",
    "PipelineRunner",
    "PromptCache",
    "PipelineStageState",
]
