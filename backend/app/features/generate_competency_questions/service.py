from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_competency_questions.schemas import (
    CompetencyQuestionArtifact,
    GenerateCompetencyQuestionsJobResponse,
    GenerateCompetencyQuestionsRequest,
)
from app.features.knowledge_base.schemas import KnowledgeBaseDocument
from app.features.knowledge_base.service import KnowledgeBaseService


class GenerateCompetencyQuestionsService:
    def __init__(
        self,
        knowledge_base_service: KnowledgeBaseService,
        extract_semantic_requirements_service: ExtractSemanticRequirementsService,
    ) -> None:
        self.knowledge_base_service = knowledge_base_service
        self.extract_semantic_requirements_service = extract_semantic_requirements_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_competency_questions")

    def start_job(
        self, payload: GenerateCompetencyQuestionsRequest
    ) -> GenerateCompetencyQuestionsJobResponse:
        knowledge_base = self.knowledge_base_service.get_knowledge_base(payload.knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{payload.knowledge_base_id}' was not found.")

        manifest = knowledge_base.manifest
        semantic_requirements_job = self.extract_semantic_requirements_service.get_job(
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

        questions = self._build_questions(knowledge_base, question_frames)
        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        competency_questions_path = job_dir / "competency_questions.json"
        created_at = datetime.now(timezone.utc)

        generic_notes = [
            "Competency questions are derived from the knowledge base criteria and semantic requirements question frames.",
            "The generation is framework-generic and depends on persisted artifacts from earlier phases.",
        ]
        bndes_specific_notes = [
            "Question wording preserves BNDES-oriented concerns such as audit rights, penalties, data protection and critical services.",
        ]
        heuristic_notes = [
            "Questions are mapped heuristically from criterion labels, intents and question frames.",
        ]

        artifact_payload = {
            "job_id": job_id,
            "knowledge_base_id": payload.knowledge_base_id,
            "onboarding_job_id": manifest.onboarding_job_id,
            "semantic_requirements_job_id": manifest.semantic_requirements_job_id,
            "semantic_bridge_job_id": manifest.semantic_bridge_job_id,
            "questions": [question.model_dump(mode="json") for question in questions],
            "generic_notes": generic_notes,
            "bndes_specific_notes": bndes_specific_notes,
            "heuristic_notes": heuristic_notes,
        }
        write_json(competency_questions_path, artifact_payload)

        response = GenerateCompetencyQuestionsJobResponse(
            job_id=job_id,
            status="completed",
            knowledge_base_id=payload.knowledge_base_id,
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
            bndes_specific_notes=bndes_specific_notes,
            heuristic_notes=heuristic_notes,
        )
        get_artifact_store().save("", "generate_competency_questions.response", response)
        return response

    def get_job(self, job_id: str) -> GenerateCompetencyQuestionsJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateCompetencyQuestionsJobResponse.model_validate(data)
        job_file = self.jobs_dir / job_id / "job.json"
        payload = read_json(job_file, default=None)
        if payload is None:
            return None
        return GenerateCompetencyQuestionsJobResponse.model_validate(payload)

    def _build_questions(
        self,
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
