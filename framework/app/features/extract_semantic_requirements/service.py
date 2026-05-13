from datetime import datetime, timezone

from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse


class ExtractSemanticRequirementsService:
    def __init__(self) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_semantic_requirements")

    def get_job(self, job_id: str) -> SemanticRequirementsJobResponse | None:
        for filename in ("semantic_requirements.json", "job.json"):
            job_file = self.jobs_dir / job_id / filename
            payload = read_json(job_file, default=None)
            if payload is not None:
                try:
                    return SemanticRequirementsJobResponse.model_validate(payload)
                except Exception:
                    return SemanticRequirementsJobResponse(
                        job_id=payload.get("job_id", job_id),
                        status="completed",
                        session_id=payload["session_id"],
                        onboarding_job_id=payload["onboarding_job_id"],
                        base_ontology_id=payload.get("base_ontology_id"),
                        ontology_bootstrap_job_id=payload.get("ontology_bootstrap_job_id"),
                        ufo_projection_job_id=payload.get("ufo_projection_job_id"),
                        created_at=datetime.now(timezone.utc),
                        completed_at=datetime.now(timezone.utc),
                        artifact_directory=str(job_file.parent),
                        semantic_requirements_path=str(job_file),
                        concept_count=len(payload.get("concepts", [])),
                        question_count=len(payload.get("question_frames", [])),
                        concepts=payload.get("concepts", []),
                        entities=payload.get("entities", []),
                        relations=payload.get("relations", []),
                        conditions=payload.get("conditions", []),
                        ambiguities=payload.get("ambiguities", []),
                        question_frames=payload.get("question_frames", []),
                        generic_notes=payload.get("generic_notes", []),
                        bndes_specific_notes=payload.get("bndes_specific_notes", []),
                        heuristic_notes=payload.get("heuristic_notes", []),
                        formal_context_summary=payload.get("formal_context_summary", {}),
                    )
        return None


# ── Module-level static API ───────────────────────────────────────────────


def get_job(job_id: str):
    """Static get_job shim used by the KOA pipeline jobs."""
    from app.factories import get_extract_semantic_requirements_service
    return get_extract_semantic_requirements_service().get_job(job_id)
