from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_competency_questions.schemas import (
    GenerateCompetencyQuestionsJobResponse,
    GenerateCompetencyQuestionsRequest,
)
from app.features.generate_competency_questions import service as generate_competency_questions_service
from app.features.extract_semantic_requirements import service as extract_semantic_requirements_service
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


def _knowledge_base():
    from app.factories import get_knowledge_base_service
    return get_knowledge_base_service()


class GenerateCompetencyQuestionsJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_competency_questions",
        label="Competency questions",
        summary="Operational questions derived directly from the knowledge base.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("generate_competency_questions")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_competency_questions")

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.get_ref("knowledge_base_id"))

    def execute(self, box: PipelineBox) -> PipelineBox:
        knowledge_base_id = str(box.get_ref("knowledge_base_id", ""))
        knowledge_base = _knowledge_base().get_knowledge_base(knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{knowledge_base_id}' was not found.")

        manifest = knowledge_base.manifest
        semantic_requirements_job = extract_semantic_requirements_service.get_job(
            manifest.semantic_requirements_job_id
        )
        if semantic_requirements_job is None:
            raise ValueError(
                f"Semantic requirements job '{manifest.semantic_requirements_job_id}' was not found."
            )

        semantic_requirements_payload = read_json(
            Path(semantic_requirements_job.semantic_requirements_path), default={}
        )
        question_frames = {
            question["question_id"]: question
            for question in semantic_requirements_payload.get("question_frames", [])
        }

        questions = generate_competency_questions_service.build_questions(knowledge_base, question_frames)
        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        competency_questions_path = job_dir / "competency_questions.json"
        created_at = datetime.now(timezone.utc)

        generic_notes = [
            "Competency questions are derived from the knowledge base criteria and semantic requirements question frames.",
            "The generation is framework-generic and depends on persisted artifacts from earlier phases.",
        ]
        case_specific_notes = [
            "Question wording preserves project-defined domain concerns supplied via the pipeline Box.",
        ]
        heuristic_notes = [
            "Questions are mapped heuristically from criterion labels, intents and question frames.",
        ]

        artifact_payload = {
            "job_id": job_id,
            "knowledge_base_id": knowledge_base_id,
            "onboarding_job_id": manifest.onboarding_job_id,
            "semantic_requirements_job_id": manifest.semantic_requirements_job_id,
            "semantic_bridge_job_id": manifest.semantic_bridge_job_id,
            "questions": [question.model_dump(mode="json") for question in questions],
            "generic_notes": generic_notes,
            "case_specific_notes": case_specific_notes,
            "heuristic_notes": heuristic_notes,
        }
        write_json(competency_questions_path, artifact_payload)

        response = GenerateCompetencyQuestionsJobResponse(
            job_id=job_id,
            status="completed",
            knowledge_base_id=knowledge_base_id,
            onboarding_job_id=manifest.onboarding_job_id,
            semantic_requirements_job_id=manifest.semantic_requirements_job_id,
            semantic_bridge_job_id=manifest.semantic_bridge_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            competency_questions_path=str(competency_questions_path),
            question_count=len(questions),
            questions=questions,
            generic_notes=generic_notes,
            case_specific_notes=case_specific_notes,
            heuristic_notes=heuristic_notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="competency_questions_job_id",
        )
        box.set_artifact("generate_competency_questions.response", response)
        box.set_artifact("generate_competency_questions.job_id", response.job_id)
        box.set_artifact("generate_competency_questions.questions", response.questions)
        box.set_artifact(
            "generate_competency_questions.artifact_directory",
            response.artifact_directory,
        )
        return box

    def start_job(self, request: GenerateCompetencyQuestionsRequest) -> GenerateCompetencyQuestionsJobResponse:
        box = PipelineBox()
        box.set_ref("knowledge_base_id", request.knowledge_base_id)
        self.execute(box)
        response = box.get_artifact("generate_competency_questions.response")
        if not isinstance(response, GenerateCompetencyQuestionsJobResponse):
            raise ValueError("Job did not produce a GenerateCompetencyQuestionsJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateCompetencyQuestionsJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateCompetencyQuestionsJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateCompetencyQuestionsJobResponse.model_validate(read_json(path, {}))
