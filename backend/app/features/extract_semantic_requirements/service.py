from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse


class ExtractSemanticRequirementsService:
    def __init__(self) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_semantic_requirements")

    def get_job(self, job_id: str) -> SemanticRequirementsJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        if not job_file.exists():
            return None
        return SemanticRequirementsJobResponse.model_validate(read_json(job_file, default={}))
