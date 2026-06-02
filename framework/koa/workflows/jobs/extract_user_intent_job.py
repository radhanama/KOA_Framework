from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.core.text_utils import slugify
from koa.features.extract_user_intent.schemas import (
    GenerateUserIntentJobResponse,
    GenerateUserIntentRequest,
    UserInformationItemArtifact,
    UserIntentArtifact,
)
from koa.features.extract_user_intent import service as extract_user_intent_service
from koa.workflows.koa.service_helpers import (
    build_focus_concepts,
    build_primary_decision_goal,
    extract_explicit_questions,
    extract_information_items,
)
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class ExtractUserIntentJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="extract_user_intent",
        label="User intent",
        summary="Unpack the user need into a decision-oriented intent artifact.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("extract_user_intent")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_user_intent")

    def validate(self, box: PipelineBox) -> bool:
        return bool(box.session_id)

    def execute(self, box: PipelineBox) -> PipelineBox:
        from koa.factories import get_user_information_needs_service

        session_id = box.session_id or ""
        source_id = box.source_id
        base_ontology_id = box.bootstrap_options.base_ontology_id or None

        session = get_user_information_needs_service().get_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")

        session_text = session.user_information_needs
        heuristic_concepts = tuple(box.artifacts.get("heuristic_concepts") or ())
        explicit_questions = extract_explicit_questions(
            session_text, fallback_concepts=heuristic_concepts
        )
        information_items = extract_information_items(session_text, explicit_questions)
        decision_policy_items = extract_user_intent_service.extract_policy_items(session.decision_policies)
        focus_concepts = build_focus_concepts(session_text, candidate_concepts=heuristic_concepts)

        user_information_artifacts = [
            *[
                UserInformationItemArtifact(
                    item_id=f"info_{index + 1:02d}",
                    content=item,
                    kind=extract_user_intent_service.classify_information_kind(item),
                )
                for index, item in enumerate(information_items)
            ],
            *[
                UserInformationItemArtifact(
                    item_id=f"policy_{index + 1:02d}",
                    content=item,
                    kind="policy_hint",
                    source="decision_policies",
                )
                for index, item in enumerate(decision_policy_items)
            ],
        ]
        user_need = session_text.strip()
        decision_dimensions = [concept.label for concept in focus_concepts] or ["Case assessment"]
        assumptions = [
            "As fontes atuais da sessao sao tratadas como o corpus principal da decisao.",
            "As perguntas explicitas do usuario devem permanecer rastreaveis ate a camada final de decisao.",
        ]
        if source_id:
            assumptions.append(
                "Os documentos enviados nesta fonte sao considerados as evidencias primarias disponiveis nesta rodada."
            )
        if base_ontology_id:
            assumptions.append(
                f"A ontologia base '{base_ontology_id}' delimita o vocabulario teorico do caso."
            )
        if decision_policy_items:
            assumptions.append(
                "As decision_policies fornecidas pelo usuario devem ser preservadas como restricoes ou preferencias explicitas da decisao."
            )

        artifact = UserIntentArtifact(
            intent_id=f"intent_{slugify(session.case_name or session_id)}",
            session_id=session_id,
            case_name=session.case_name,
            user_need=user_need,
            user_informations=user_information_artifacts,
            decision_policies=decision_policy_items,
            explicit_questions=explicit_questions,
            focus_concept_ids=[concept.concept_id for concept in focus_concepts],
            decision_dimensions=decision_dimensions,
            primary_decision_goal=(
                box.artifacts.get("primary_decision_goal")
                or build_primary_decision_goal(session_text)
            ),
            decision_scope=(
                box.artifacts.get("decision_scope")
                or "Analise do caso com evidencia rastreavel, grounding formal e saida orientada a decisao."
            ),
            decision_subject=session.case_name or (
                box.artifacts.get("case_corpus_label") or "fontes do caso"
            ),
            requested_outputs=["decision_list", "alternative_explanations", "consistency_status"],
            assumptions=assumptions,
            success_criteria=[
                "As perguntas explicitas devem ser preservadas como alvos avaliaveis.",
                "A saida final deve manter alternativas de decisao em vez de colapsar para uma unica frase.",
                "Cada alternativa precisa ser explicada e acompanhada por um consistency_status.",
            ],
            summary=extract_user_intent_service.build_summary(
                case_name=session.case_name,
                decision_dimensions=decision_dimensions,
                explicit_questions=explicit_questions,
            ),
        )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        user_intent_path = job_dir / "user_intent.json"
        notes = [
            "Este artefato torna explicito o Passo 0 do KOA: unpacking do user intent.",
            "O v2 ja tinha o texto do user need; o v3 agora materializa o intent como artefato proprio.",
        ]
        write_json(
            user_intent_path,
            {
                "job_id": job_id,
                "session_id": session_id,
                "source_id": source_id,
                "base_ontology_id": base_ontology_id,
                "user_intent": artifact.model_dump(mode="json"),
                "notes": notes,
            },
        )

        response = GenerateUserIntentJobResponse(
            job_id=job_id,
            status="completed",
            session_id=session_id,
            source_id=source_id,
            base_ontology_id=base_ontology_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            user_intent_path=str(user_intent_path),
            information_count=len(user_information_artifacts),
            question_count=len(explicit_questions),
            focus_count=len(decision_dimensions),
            user_intent=artifact,
            notes=notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="user_intent_job_id",
        )
        box.set_artifact("extract_user_intent.response", response)
        box.set_artifact("extract_user_intent.job_id", response.job_id)
        box.set_artifact("extract_user_intent.user_intent", response.user_intent)
        return box

    def start_job(self, request: GenerateUserIntentRequest) -> GenerateUserIntentJobResponse:
        box = PipelineBox()
        box.session_id = request.session_id
        if request.source_id:
            box.source_id = request.source_id
        if request.base_ontology_id:
            box.bootstrap_options.base_ontology_id = request.base_ontology_id
        self.execute(box)
        response = box.get_artifact("extract_user_intent.response")
        if not isinstance(response, GenerateUserIntentJobResponse):
            raise ValueError("Job did not produce a GenerateUserIntentJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateUserIntentJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateUserIntentJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateUserIntentJobResponse.model_validate(read_json(path, {}))
