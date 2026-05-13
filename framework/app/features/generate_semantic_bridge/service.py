from datetime import datetime, timezone

from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse


class GenerateSemanticBridgeService:
    def __init__(self) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_bridge")

    def get_job(self, job_id: str) -> SemanticBridgeJobResponse | None:
        for filename in ("semantic_bridge.json", "job.json"):
            job_file = self.jobs_dir / job_id / filename
            payload = read_json(job_file, default=None)
            if payload is not None:
                try:
                    return SemanticBridgeJobResponse.model_validate(payload)
                except Exception:
                    return SemanticBridgeJobResponse(
                        job_id=payload.get("job_id", job_id),
                        status="completed",
                        semantic_requirements_job_id=payload["semantic_requirements_job_id"],
                        created_at=datetime.now(timezone.utc),
                        completed_at=datetime.now(timezone.utc),
                        artifact_directory=str(job_file.parent),
                        semantic_bridge_path=str(job_file),
                        criterion_count=len(payload.get("criteria", [])),
                        signature_count=len(payload.get("signatures", [])),
                        criteria=payload.get("criteria", []),
                        signatures=payload.get("signatures", []),
                        mappings=payload.get("mappings", []),
                        conditions=payload.get("conditions", []),
                        generic_notes=payload.get("generic_notes", []),
                        bndes_specific_notes=payload.get("bndes_specific_notes", []),
                        heuristic_notes=payload.get("heuristic_notes", []),
                    )
        return None


def get_job(job_id: str):
    from app.factories import get_generate_semantic_bridge_service
    return get_generate_semantic_bridge_service().get_job(job_id)
