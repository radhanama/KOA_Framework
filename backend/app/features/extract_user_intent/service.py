from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.core.text_utils import slugify
from app.features.extract_user_intent.schemas import (
    GenerateUserIntentJobResponse,
    GenerateUserIntentRequest,
    UserInformationItemArtifact,
    UserIntentArtifact,
)
from app.workflows.koa.service_helpers import (
    build_focus_concepts,
    build_primary_decision_goal,
    extract_explicit_questions,
    extract_information_items,
    normalize_text,
)
from app.features.user_information_needs.service import UserInformationNeedsService


class ExtractUserIntentService:
    def __init__(self, user_information_needs_service: UserInformationNeedsService) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "extract_user_intent")

    def start_job(self, payload: GenerateUserIntentRequest) -> GenerateUserIntentJobResponse:
        session = self.user_information_needs_service.get_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")

        session_text = session.user_information_needs
        explicit_questions = extract_explicit_questions(session_text)
        information_items = extract_information_items(session_text, explicit_questions)
        decision_policy_items = self._extract_policy_items(session.decision_policies)
        focus_concepts = build_focus_concepts(session_text)

        user_information_artifacts = [
            *[
                UserInformationItemArtifact(
                    item_id=f"info_{index + 1:02d}",
                    content=item,
                    kind=self._classify_information_kind(item),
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
        if payload.source_id:
            assumptions.append(
                "Os documentos enviados nesta fonte sao considerados as evidencias primarias disponiveis nesta rodada."
            )
        if payload.base_ontology_id:
            assumptions.append(
                f"A ontologia base '{payload.base_ontology_id}' delimita o vocabulario teorico do caso."
            )
        if decision_policy_items:
            assumptions.append(
                "As decision_policies fornecidas pelo usuario devem ser preservadas como restricoes ou preferencias explicitas da decisao."
            )

        artifact = UserIntentArtifact(
            intent_id=f"intent_{slugify(session.case_name or payload.session_id)}",
            session_id=payload.session_id,
            case_name=session.case_name,
            user_need=user_need,
            user_informations=user_information_artifacts,
            decision_policies=decision_policy_items,
            explicit_questions=explicit_questions,
            focus_concept_ids=[concept.concept_id for concept in focus_concepts],
            decision_dimensions=decision_dimensions,
            primary_decision_goal=build_primary_decision_goal(session_text),
            decision_scope="Analise contratual BNDES com evidencia rastreavel, grounding formal e saida orientada a decisao.",
            decision_subject=session.case_name or "contratos enviados",
            requested_outputs=[
                "decision_list",
                "alternative_explanations",
                "consistency_status",
            ],
            assumptions=assumptions,
            success_criteria=[
                "As perguntas explicitas devem ser preservadas como alvos avaliaveis.",
                "A saida final deve manter alternativas de decisao em vez de colapsar para uma unica frase.",
                "Cada alternativa precisa ser explicada e acompanhada por um consistency_status.",
            ],
            summary=self._build_summary(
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
                "session_id": payload.session_id,
                "source_id": payload.source_id,
                "base_ontology_id": payload.base_ontology_id,
                "user_intent": artifact.model_dump(mode="json"),
                "notes": notes,
            },
        )

        response = GenerateUserIntentJobResponse(
            job_id=job_id,
            status="completed",
            session_id=payload.session_id,
            source_id=payload.source_id,
            base_ontology_id=payload.base_ontology_id,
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
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateUserIntentJobResponse | None:
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateUserIntentJobResponse.model_validate(payload)

    def _classify_information_kind(self, item: str) -> str:
        lowered = normalize_text(item)
        if any(token in lowered for token in ("deve", "must", "precisa", "should")):
            return "constraint"
        if any(token in lowered for token in ("classific", "critica", "criticidade", "matriz", "avali")):
            return "goal"
        if any(token in lowered for token in ("politica", "policy", "threshold")):
            return "policy_hint"
        return "context"

    def _build_summary(
        self,
        *,
        case_name: str | None,
        decision_dimensions: list[str],
        explicit_questions: list[str],
    ) -> str:
        dimensions_text = ", ".join(decision_dimensions[:4]) if decision_dimensions else "case assessment"
        question_count = len(explicit_questions)
        case_label = case_name or "Caso atual"
        return (
            f"{case_label}: o intent principal e construir uma decisao rastreavel sobre "
            f"{dimensions_text.lower()}, preservando {question_count} pergunta(s) explicita(s) do usuario "
            "e qualquer politica decisoria fornecida para esta rodada."
        )

    def _extract_policy_items(self, raw_value: str | None) -> list[str]:
        if not raw_value:
            return []
        items: list[str] = []
        seen: set[str] = set()
        for raw_line in raw_value.splitlines():
            for fragment in raw_line.split(";"):
                candidate = fragment.strip(" -:\t")
                if not candidate:
                    continue
                normalized = normalize_text(candidate)
                if normalized in seen:
                    continue
                seen.add(normalized)
                items.append(candidate)
        return items
