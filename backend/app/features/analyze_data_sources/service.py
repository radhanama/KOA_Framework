"""Static helpers for the analyze_data_sources feature."""
from __future__ import annotations

from app.features.analyze_data_sources.schemas import (
    DataSourceRequirementArtifact,
    GenerateDataSourceAnalysisJobResponse,
)
from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "analyze_data_sources")


def get_job(job_id: str) -> GenerateDataSourceAnalysisJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateDataSourceAnalysisJobResponse.model_validate(data)
    payload = read_json(JOBS_DIR / job_id / "job.json", default=None)
    if payload is None:
        return None
    return GenerateDataSourceAnalysisJobResponse.model_validate(payload)


def build_requirement(
    *,
    requirement_id: str,
    label: str,
    status: str,
    coverage_tags: list[str],
    satisfied_by_source_keys: list[str],
    rationale: str,
    suggested_examples: list[str],
) -> DataSourceRequirementArtifact:
    return DataSourceRequirementArtifact(
        requirement_id=requirement_id,
        label=label,
        category="required",
        status=status,
        coverage_tags=coverage_tags,
        satisfied_by_source_keys=satisfied_by_source_keys,
        rationale=rationale,
        suggested_examples=suggested_examples,
    )
