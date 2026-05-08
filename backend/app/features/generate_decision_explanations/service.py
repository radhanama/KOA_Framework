from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_decision_explanations.schemas import (
    DecisionExplanationEvidenceArtifact,
    DecisionItemExplanationArtifact,
    GenerateDecisionExplanationsJobResponse,
    GenerateDecisionExplanationsRequest,
)
from app.features.generate_decision_list.service import GenerateDecisionListService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService


class GenerateDecisionExplanationsService:
    def __init__(
        self,
        generate_decision_list_service: GenerateDecisionListService,
        generate_answers_service: GenerateAnswersService,
        generate_semantic_ground_service: GenerateSemanticGroundService,
    ) -> None:
        self.generate_decision_list_service = generate_decision_list_service
        self.generate_answers_service = generate_answers_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_explanations")

    def start_job(
        self,
        payload: GenerateDecisionExplanationsRequest,
    ) -> GenerateDecisionExplanationsJobResponse:
        decision_list_job = self.generate_decision_list_service.get_job(payload.decision_list_job_id)
        if decision_list_job is None:
            raise ValueError(f"Decision list job '{payload.decision_list_job_id}' was not found.")
        answers_job = self.generate_answers_service.get_job(payload.answers_job_id)
        if answers_job is None:
            raise ValueError(f"Answers job '{payload.answers_job_id}' was not found.")
        semantic_ground_job = self.generate_semantic_ground_service.get_job(
            payload.semantic_ground_job_id
        )
        if semantic_ground_job is None:
            raise ValueError(
                f"Semantic ground job '{payload.semantic_ground_job_id}' was not found."
            )

        answer_by_id = {answer.answer_id: answer for answer in answers_job.answers}
        link_by_criterion = {link.criterion_id: link for link in semantic_ground_job.links}
        explanations: list[DecisionItemExplanationArtifact] = []
        for item in decision_list_job.decision_list:
            supporting_answers = [
                answer_by_id[answer_id]
                for answer_id in item.supporting_answer_ids
                if answer_id in answer_by_id
            ]
            evidence_refs: list[DecisionExplanationEvidenceArtifact] = []
            trace: list[str] = []
            for answer in supporting_answers[:3]:
                link = link_by_criterion.get(answer.criterion_id)
                for evidence in answer.evidences[:2]:
                    evidence_refs.append(
                        DecisionExplanationEvidenceArtifact(
                            evidence_id=evidence.evidence_id,
                            contract_id=evidence.contract_id,
                            clause_title=evidence.clause_title,
                            evidence_excerpt=evidence.evidence_excerpt,
                        )
                    )
                    trace.append(
                        f"{evidence.clause_title} -> {answer.criterion_id} -> "
                        f"{link.grounding_verdict if link else 'no_grounding'} -> {item.decision_label}"
                    )
            explanations.append(
                DecisionItemExplanationArtifact(
                    decision_item_id=item.decision_item_id,
                    decision_label=item.decision_label,
                    short_explanation=self._build_short_explanation(item),
                    technical_explanation=self._build_technical_explanation(item),
                    supporting_answer_ids=item.supporting_answer_ids,
                    supporting_criterion_ids=item.supporting_criterion_ids,
                    supporting_evidences=evidence_refs[:6],
                    why_not_higher=self._why_not_higher(item.decision_level),
                    why_not_lower=self._why_not_lower(item),
                    cross_artifact_trace=trace[:8],
                )
            )

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        decision_explanations_path = job_dir / "decision_explanations.json"
        notes = [
            "Este artefato cobre o Passo 8 do KOA: explanation for each decision_list item.",
            "Cada item preserva um rastro cruzado entre evidence -> criterion -> grounding -> alternative.",
        ]
        write_json(
            decision_explanations_path,
            {
                "job_id": job_id,
                "decision_list_job_id": payload.decision_list_job_id,
                "answers_job_id": payload.answers_job_id,
                "semantic_ground_job_id": payload.semantic_ground_job_id,
                "explanations": [item.model_dump(mode="json") for item in explanations],
                "notes": notes,
            },
        )

        response = GenerateDecisionExplanationsJobResponse(
            job_id=job_id,
            status="completed",
            decision_list_job_id=payload.decision_list_job_id,
            answers_job_id=payload.answers_job_id,
            semantic_ground_job_id=payload.semantic_ground_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            decision_explanations_path=str(decision_explanations_path),
            explanation_count=len(explanations),
            explanations=explanations,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateDecisionExplanationsJobResponse | None:
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateDecisionExplanationsJobResponse.model_validate(payload)

    def _build_short_explanation(self, item) -> str:
        if item.decision_status == "recommended":
            return (
                f"{item.decision_label} ficou no topo porque concentrou os sinais mais fortes "
                f"e score {item.support_score}."
            )
        if item.decision_level == "insufficient":
            return (
                "Esta alternativa permanece forte quando a evidencia e os gaps abertos impedem "
                "uma classificacao segura."
            )
        return (
            f"{item.decision_label} permanece como alternativa, mas nao foi a opcao mais "
            "sustentada nesta rodada."
        )

    def _build_technical_explanation(self, item) -> str:
        return (
            f"O item usa {len(item.supporting_answer_ids)} answer(s), "
            f"{len(item.supporting_criterion_ids)} criterion/criteria, "
            f"{len(item.supporting_link_ids)} formal link(s) e {len(item.open_gap_ids)} gap(s) aberto(s). "
            f"Sinais de apoio: {', '.join(item.supporting_signals) or 'nenhum'}. "
            f"Sinais contraditorios: {', '.join(item.contradictory_signals) or 'nenhum'}."
        )

    def _why_not_higher(self, decision_level: str) -> list[str]:
        mapping = {
            "critical": ["Nao existe alternativa mais alta nesta escala."],
            "high": [
                "Faltaram gatilhos explicitos de nivel critico, como hospedar sistemas ou operar identidade/redes/seguranca."
            ],
            "medium": [
                "Nao houve combinacao suficiente de fatores principais para justificar alta criticidade."
            ],
            "low": [
                "A alternativa nao sobe porque faltam fatores principais sustentados por evidence e grounding."
            ],
            "insufficient": [
                "A classificacao nao sobe porque o caso ainda preserva gaps ou ausencia de prova forte."
            ],
        }
        return mapping.get(decision_level, [])

    def _why_not_lower(self, item) -> list[str]:
        if item.supporting_signals:
            return [
                f"Sinais sustentados impedem uma classificacao inferior: {', '.join(item.supporting_signals[:4])}."
            ]
        if item.decision_level == "insufficient":
            return [
                "O caso nao desce para baixa criticidade porque a ausencia de evidencia nao equivale a evidencia negativa."
            ]
        return [
            "Nao ha suporte suficiente para justificar uma alternativa ainda mais baixa sem apagar sinais relevantes."
        ]
