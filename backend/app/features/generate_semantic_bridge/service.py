from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse


class GenerateSemanticBridgeService:
    def __init__(self) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_bridge")

    def get_job(self, job_id: str) -> SemanticBridgeJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        if not job_file.exists():
            return None
        return SemanticBridgeJobResponse.model_validate(read_json(job_file, default={}))
