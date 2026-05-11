"""Static helpers for the generate_competency_questions feature."""
from __future__ import annotations

from datetime import datetime, timezone

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_competency_questions.schemas import (
    CompetencyQuestionArtifact,
    GenerateCompetencyQuestionsJobResponse,
)
from app.features.knowledge_base.schemas import KnowledgeBaseDocument


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "generate_competency_questions")


def get_job(job_id: str) -> GenerateCompetencyQuestionsJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateCompetencyQuestionsJobResponse.model_validate(data)
    for filename in ("competency_questions.json", "job.json"):
        job_file = JOBS_DIR / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return GenerateCompetencyQuestionsJobResponse.model_validate(payload)
        except Exception:
            return GenerateCompetencyQuestionsJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                knowledge_base_id=payload["knowledge_base_id"],
                onboarding_job_id=payload["onboarding_job_id"],
                semantic_requirements_job_id=payload["semantic_requirements_job_id"],
                semantic_bridge_job_id=payload["semantic_bridge_job_id"],
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                competency_questions_path=str(job_file),
                question_count=len(payload.get("questions", [])),
                questions=payload.get("questions", []),
                generic_notes=payload.get("generic_notes", []),
                bndes_specific_notes=payload.get("bndes_specific_notes", []),
                heuristic_notes=payload.get("heuristic_notes", []),
            )
    return None


def build_questions(
    knowledge_base: KnowledgeBaseDocument,
    question_frames: dict[str, dict],
) -> list[CompetencyQuestionArtifact]:
    questions: list[CompetencyQuestionArtifact] = []
    for criterion in knowledge_base.criteria:
        frame = question_frames.get(criterion.question_id)
        if frame:
            question_text = frame["question"]
            intent = frame["intent"]
            source_question_id = frame["question_id"]
        else:
            question_text = f"How does the contract address {criterion.label.lower()}?"
            intent = criterion.intent
            source_question_id = None

        questions.append(
            CompetencyQuestionArtifact(
                question_id=f"cq_{criterion.criterion_id}",
                question=question_text,
                intent=intent,
                criterion_id=criterion.criterion_id,
                source_question_id=source_question_id,
                target_concepts=criterion.target_concepts,
                target_entity_ids=criterion.target_entity_ids,
                target_relation_ids=criterion.target_relation_ids,
                required_condition_ids=criterion.required_condition_ids,
                contracts_covered=criterion.contract_ids,
                evidence_count=criterion.evidence_count,
                source_artifacts=[
                    "knowledge_base",
                    "extract_semantic_requirements",
                    "generate_semantic_bridge",
                ],
            )
        )
    return questions
