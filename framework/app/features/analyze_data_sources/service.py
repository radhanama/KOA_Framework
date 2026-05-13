"""Static helpers for the analyze_data_sources feature."""
from __future__ import annotations

from datetime import datetime, timezone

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
    for filename in ("data_source_analysis.json", "job.json"):
        job_file = JOBS_DIR / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return GenerateDataSourceAnalysisJobResponse.model_validate(payload)
        except Exception:
            return GenerateDataSourceAnalysisJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                session_id=payload["session_id"],
                source_id=payload["source_id"],
                user_intent_job_id=payload["user_intent_job_id"],
                decision_logic_job_id=payload["decision_logic_job_id"],
                base_ontology_id=payload.get("base_ontology_id"),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                data_source_analysis_path=str(job_file),
                available_count=len(payload.get("available_data_sources", [])),
                required_count=len(payload.get("required_data_sources", [])),
                missing_count=len(payload.get("missing_data_sources", [])),
                complementary_count=len(payload.get("complementary_data_sources", [])),
                available_data_sources=payload.get("available_data_sources", []),
                required_data_sources=payload.get("required_data_sources", []),
                missing_data_sources=payload.get("missing_data_sources", []),
                complementary_data_sources=payload.get("complementary_data_sources", []),
                notes=payload.get("notes", []),
            )
    return None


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
