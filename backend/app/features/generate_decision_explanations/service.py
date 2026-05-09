from __future__ import annotations

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_answers.service import GenerateAnswersService
from app.features.generate_decision_explanations.schemas import (
    GenerateDecisionExplanationsJobResponse,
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

    def get_job(self, job_id: str) -> GenerateDecisionExplanationsJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDecisionExplanationsJobResponse.model_validate(data)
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
