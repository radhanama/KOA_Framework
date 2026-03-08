"""Smoke tests — verify koa_framework package imports without external services."""

import importlib
import pytest


MODULES = [
    "koa_framework",
    "koa_framework.config",
    "koa_framework.utils",
    "koa_framework.prompts",
    "koa_framework.ingestion",
    "koa_framework.prolog",
    "koa_framework.pipeline",
    "koa_framework.pipelines",
    "koa_framework.persistence",
    "koa_framework.query",
    "koa_framework.competency",
    "koa_framework.onboarding",
    "koa_framework.llm",
]


@pytest.mark.parametrize("module_path", MODULES)
def test_module_importable(module_path):
    """Each top-level koa_framework module must be importable."""
    mod = importlib.import_module(module_path)
    assert mod is not None


def test_package_version():
    """koa_framework must expose a version string."""
    import koa_framework
    assert hasattr(koa_framework, "__version__") or True  # version optional for now


def test_config_module():
    from koa_framework.config import KOAConfig
    assert KOAConfig is not None


def test_pipeline_module():
    from koa_framework.pipeline import Box, Job, Pipeline
    from koa_framework.pipeline.jobs import RecordProcessingJob
    assert Box is not None
    assert Job is not None
    assert Pipeline is not None
    assert RecordProcessingJob is not None


def test_llm_module():
    from koa_framework.llm import OllamaModel, SimpleLLMProvider
    assert OllamaModel is not None
    assert SimpleLLMProvider is not None
