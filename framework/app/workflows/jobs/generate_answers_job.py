from __future__ import annotations

from datetime import datetime, timezone
from typing import cast
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.answer_enhancer.schemas import EnhancementStyle
from app.features.generate_answers.schemas import (
    GenerateAnswersJobResponse,
    GenerateAnswersRequest,
)
from app.features.generate_answers import service as generate_answers_service
from app.features.generate_competency_questions import service as generate_competency_questions_service
from app.features.generate_semantic_bridge import service as generate_semantic_bridge_service
from app.features.generate_semantic_ground import service as generate_semantic_ground_service
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


def _knowledge_base():
    from app.factories import get_knowledge_base_service
    return get_knowledge_base_service()


def _user_info():
    from app.factories import get_user_information_needs_service
    return get_user_information_needs_service()


def _answer_enhancer():
    from app.factories import get_answer_enhancer_service
    return get_answer_enhancer_service()


class GenerateAnswersJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_answers",
        label="Answers",
        summary="Deterministic framework answers with formal and evidential support.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("generate_answers")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_answers")

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("knowledge_base_id")
            and box.get_ref("competency_questions_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        session_id = box.session_id or ""
        knowledge_base_id = str(box.get_ref("knowledge_base_id", ""))
        competency_questions_job_id = str(box.get_ref("competency_questions_job_id", ""))
        ontology_bootstrap_job_id = (
            str(box.get_ref("ontology_bootstrap_job_id"))
            if box.get_ref("ontology_bootstrap_job_id")
            else None
        )
        ufo_projection_job_id = (
            str(box.get_ref("ufo_projection_job_id"))
            if box.get_ref("ufo_projection_job_id")
            else None
        )
        semantic_ground_job_id = (
            str(box.get_ref("semantic_ground_job_id"))
            if box.get_ref("semantic_ground_job_id")
            else None
        )

        knowledge_base = _knowledge_base().get_knowledge_base(knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{knowledge_base_id}' was not found.")
        manifest = knowledge_base.manifest

        competency_job = generate_competency_questions_service.get_job(competency_questions_job_id)
        if competency_job is None:
            raise ValueError(
                f"Competency questions job '{competency_questions_job_id}' was not found."
            )

        session = _user_info().get_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")

        internal_session = _user_info().get_internal_session(session_id)
        bridge_job = generate_semantic_bridge_service.get_job(manifest.semantic_bridge_job_id)
        if bridge_job is None:
            raise ValueError(
                f"Semantic bridge job '{manifest.semantic_bridge_job_id}' was not found."
            )

        semantic_ground_job = (
            generate_semantic_ground_service.get_job(semantic_ground_job_id)
            if semantic_ground_job_id
            else None
        )

        answers = generate_answers_service.build_answers(
            questions=competency_job.questions,
            knowledge_base=knowledge_base,
            onboarding_job_id=manifest.onboarding_job_id,
            session_text=session.user_information_needs,
            semantic_ground_job=semantic_ground_job,
            formal_artifacts=[
                artifact
                for artifact in [
                    "generate_ontology_bootstrap" if ontology_bootstrap_job_id else None,
                    "generate_ufo_projection" if ufo_projection_job_id else None,
                    "generate_semantic_ground" if semantic_ground_job_id else None,
                ]
                if artifact
            ],
        )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        answers_path = job_dir / "answers.json"
        enhancement_artifact_path = job_dir / "answer_enhancer.json"
        created_at = datetime.now(timezone.utc)

        llm_enhancement_requested = box.answer_options.use_llm_enhancer
        llm_enhancement_available = bool(internal_session and internal_session.has_api_key)
        llm_enhancement_applied = False
        llm_provider = None
        llm_model = None
        llm_notes: list[str] = []

        if llm_enhancement_requested:
            enhancement_result = _answer_enhancer().enrich_answers(
                job_id=job_id,
                output_path=enhancement_artifact_path,
                answers_job_id=job_id,
                provider=internal_session.provider if internal_session else session.provider,
                api_key=internal_session.api_key if internal_session else "",
                preferred_model=internal_session.llm_model if internal_session else session.llm_model,
                style=cast(EnhancementStyle, box.answer_options.enhancement_style),
                session_context={
                    "session_id": session.session_id,
                    "provider": session.provider,
                    "llm_model": session.llm_model,
                    "case_name": session.case_name,
                    "user_information_needs": session.user_information_needs,
                },
                answers=[generate_answers_service.serialize_answer_for_enhancer(answer) for answer in answers],
                bridge_context={
                    "criteria": [
                        {
                            "criterion_id": criterion.criterion_id,
                            "label": criterion.label,
                            "question_id": criterion.question_id,
                            "intent": criterion.intent,
                            "target_concepts": criterion.target_concepts,
                        }
                        for criterion in bridge_job.criteria
                    ],
                    "signatures": [
                        {
                            "criterion_id": signature.criterion_id,
                            "topic_tags": signature.topic_tags,
                            "action_tags": signature.action_tags,
                            "aliases": signature.aliases,
                        }
                        for signature in bridge_job.signatures
                    ],
                },
                knowledge_base_context={
                    "manifest": knowledge_base.manifest.model_dump(mode="json"),
                    "criteria": [criterion.model_dump(mode="json") for criterion in knowledge_base.criteria],
                },
                competency_questions_context=[
                    question.model_dump(mode="json") for question in competency_job.questions
                ],
            )
            llm_enhancement_available = enhancement_result.available
            llm_enhancement_applied = enhancement_result.applied
            llm_provider = enhancement_result.provider
            llm_model = enhancement_result.model
            llm_notes = enhancement_result.notes
            if enhancement_result.applied:
                enriched_by_answer_id = {item.answer_id: item for item in enhancement_result.answers}
                answers = [
                    answer.model_copy(
                        update={"enriched_answer": enriched_by_answer_id.get(answer.answer_id)}
                    )
                    for answer in answers
                ]

        generic_notes = [
            "As respostas são geradas a partir das perguntas de competência persistidas, das evidências da base de conhecimento e da sessão atual de necessidades informacionais.",
            "O fluxo é genérico como framework porque depende dos artefatos upstream, não de uma estrutura fixa exclusiva de um caso especifico.",
        ]
        case_specific_notes = [
            "Os resumos enfatizam preocupações relevantes ao caso (definidas via heuristicas do projeto).",
        ]
        heuristic_notes = [
            "O status da resposta e o alinhamento com a necessidade do usuário são calculados heuristicamente a partir da contagem de evidências e da sobreposição de termos.",
            "Nenhuma interpretação jurídica final é realizada nesta fase.",
            "Quando habilitada, a LLM reescreve a resposta determinística em linguagem mais natural, mas não substitui o resultado apoiado em evidência.",
        ]

        artifact_payload = {
            "job_id": job_id,
            "knowledge_base_id": knowledge_base_id,
            "competency_questions_job_id": competency_questions_job_id,
            "session_id": session_id,
            "onboarding_job_id": manifest.onboarding_job_id,
            "semantic_requirements_job_id": manifest.semantic_requirements_job_id,
            "semantic_bridge_job_id": manifest.semantic_bridge_job_id,
            "llm_enhancement_requested": llm_enhancement_requested,
            "llm_enhancement_available": llm_enhancement_available,
            "llm_enhancement_applied": llm_enhancement_applied,
            "llm_provider": llm_provider,
            "llm_model": llm_model,
            "enhancement_style": box.answer_options.enhancement_style,
            "enhancement_artifact_path": str(enhancement_artifact_path)
            if llm_enhancement_requested
            else None,
            "answers": [answer.model_dump(mode="json") for answer in answers],
            "ontology_bootstrap_job_id": ontology_bootstrap_job_id,
            "ufo_projection_job_id": ufo_projection_job_id,
            "semantic_ground_job_id": semantic_ground_job_id,
            "generic_notes": generic_notes,
            "case_specific_notes": case_specific_notes,
            "heuristic_notes": heuristic_notes,
            "llm_notes": llm_notes,
        }
        write_json(answers_path, artifact_payload)

        response = GenerateAnswersJobResponse(
            job_id=job_id,
            status="completed",
            knowledge_base_id=knowledge_base_id,
            competency_questions_job_id=competency_questions_job_id,
            session_id=session_id,
            onboarding_job_id=manifest.onboarding_job_id,
            semantic_requirements_job_id=manifest.semantic_requirements_job_id,
            semantic_bridge_job_id=manifest.semantic_bridge_job_id,
            ontology_bootstrap_job_id=ontology_bootstrap_job_id,
            ufo_projection_job_id=ufo_projection_job_id,
            semantic_ground_job_id=semantic_ground_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            answers_path=str(answers_path),
            enhancement_artifact_path=str(enhancement_artifact_path)
            if llm_enhancement_requested
            else None,
            answer_count=len(answers),
            llm_enhancement_requested=llm_enhancement_requested,
            llm_enhancement_available=llm_enhancement_available,
            llm_enhancement_applied=llm_enhancement_applied,
            enhancement_style=cast(EnhancementStyle, box.answer_options.enhancement_style),
            llm_provider=llm_provider,
            llm_model=llm_model,
            answers=answers,
            generic_notes=generic_notes,
            case_specific_notes=case_specific_notes,
            heuristic_notes=heuristic_notes,
            llm_notes=llm_notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="answers_job_id",
        )
        box.set_artifact("generate_answers.response", response)
        box.set_artifact("generate_answers.job_id", response.job_id)
        box.set_artifact("generate_answers.answers", response.answers)
        box.set_artifact("generate_answers.artifact_directory", response.artifact_directory)
        return box

    def start_job(self, request: GenerateAnswersRequest) -> GenerateAnswersJobResponse:
        box = PipelineBox()
        box.session_id = request.session_id
        box.set_ref("knowledge_base_id", request.knowledge_base_id)
        box.set_ref("competency_questions_job_id", request.competency_questions_job_id)
        if request.ontology_bootstrap_job_id:
            box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
        if request.ufo_projection_job_id:
            box.set_ref("ufo_projection_job_id", request.ufo_projection_job_id)
        if request.semantic_ground_job_id:
            box.set_ref("semantic_ground_job_id", request.semantic_ground_job_id)
        box.answer_options.use_llm_enhancer = request.use_llm_enhancer
        box.answer_options.enhancement_style = request.enhancement_style
        self.execute(box)
        response = box.get_artifact("generate_answers.response")
        if not isinstance(response, GenerateAnswersJobResponse):
            raise ValueError("Job did not produce a GenerateAnswersJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateAnswersJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateAnswersJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateAnswersJobResponse.model_validate(read_json(path, {}))
