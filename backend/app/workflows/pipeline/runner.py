from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, write_json
from app.core.paths import ARTIFACTS_DIR
from app.workflows.pipeline.box import PipelineBox
from app.workflows.pipeline.pipeline import Pipeline


@dataclass(slots=True)
class PipelineRunContext:
    """Configuration and persistence details for a v2 pipeline run."""

    pipeline_name: str
    root_dir: Path = field(default_factory=lambda: ensure_directory(ARTIFACTS_DIR / "v2"))
    run_id: str = field(default_factory=lambda: str(uuid4()))

    @property
    def pipeline_dir(self) -> Path:
        return ensure_directory(self.root_dir / self.pipeline_name)

    @property
    def run_dir(self) -> Path:
        return ensure_directory(self.pipeline_dir / self.run_id)


@dataclass(slots=True)
class PipelineRunResult:
    pipeline_name: str
    run_id: str
    artifact_directory: str
    started_at: datetime
    completed_at: datetime
    skipped_jobs: list[str]
    metadata: dict[str, object]
    refs: dict[str, object]
    stages: dict[str, object]


class PipelineRunner:
    """Coordinates box initialization plus persisted metadata for v2 runs."""

    def __init__(self, pipeline: Pipeline) -> None:
        self.pipeline = pipeline

    def run(
        self,
        box: PipelineBox | None = None,
        context: PipelineRunContext | None = None,
        *,
        on_job_start=None,
        on_job_skipped=None,
        should_continue_after=None,
    ) -> tuple[PipelineBox, PipelineRunResult]:
        active_context = context or PipelineRunContext(pipeline_name=self.pipeline.name)
        started_at = datetime.now(timezone.utc)
        active_box = box or PipelineBox()
        active_box.pipeline_name = self.pipeline.name
        active_box.run_id = active_context.run_id
        active_box.root_artifact_dir = active_context.pipeline_dir
        active_box.run_artifact_dir = active_context.run_dir

        final_box = self.pipeline.run(
            active_box,
            on_job_start=on_job_start,
            on_job_skipped=on_job_skipped,
            should_continue_after=should_continue_after,
        )
        completed_at = datetime.now(timezone.utc)
        result = PipelineRunResult(
            pipeline_name=self.pipeline.name,
            run_id=active_context.run_id,
            artifact_directory=str(active_context.run_dir),
            started_at=started_at,
            completed_at=completed_at,
            skipped_jobs=list(final_box.skipped_jobs),
            metadata=dict(final_box.metadata),
            refs=asdict(final_box.refs),
            stages={
                name: {
                    "job_id": state.job_id,
                    "artifact_directory": state.artifact_directory,
                    "data": dict(state.data),
                }
                for name, state in final_box.stages.items()
            },
        )
        write_json(
            active_context.run_dir / "pipeline_run.json",
            {
                "pipeline_name": result.pipeline_name,
                "run_id": result.run_id,
                "artifact_directory": result.artifact_directory,
                "started_at": result.started_at.isoformat(),
                "completed_at": result.completed_at.isoformat(),
                "skipped_jobs": result.skipped_jobs,
                "metadata": result.metadata,
                "refs": result.refs,
                "stages": result.stages,
            },
        )
        return final_box, result
