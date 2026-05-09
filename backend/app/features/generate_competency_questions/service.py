from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_competency_questions.schemas import (
    CompetencyQuestionArtifact,
    GenerateCompetencyQuestionsJobResponse,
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
