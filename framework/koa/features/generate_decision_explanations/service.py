"""Static helpers for the generate_decision_explanations feature."""
from __future__ import annotations

from datetime import datetime, timezone

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.generate_decision_explanations.schemas import (
    GenerateDecisionExplanationsJobResponse,
)


JOBS_DIR = ensure_directory(ARTIFACTS_DIR / "generate_decision_explanations")


def get_job(job_id: str) -> GenerateDecisionExplanationsJobResponse | None:
    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateDecisionExplanationsJobResponse.model_validate(data)
    for filename in ("decision_explanations.json", "job.json"):
        job_file = JOBS_DIR / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return GenerateDecisionExplanationsJobResponse.model_validate(payload)
        except Exception:
            return GenerateDecisionExplanationsJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                decision_list_job_id=payload.get("decision_list_job_id", ""),
                answers_job_id=payload.get("answers_job_id", ""),
                semantic_ground_job_id=payload.get("semantic_ground_job_id", ""),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                decision_explanations_path=str(job_file.parent / "decision_explanations.json"),
                explanation_count=len(payload.get("explanations", [])),
                explanations=payload.get("explanations", []),
                notes=payload.get("notes", []),
            )
    return None


def build_short_explanation(item) -> str:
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


def build_technical_explanation(item) -> str:
    return (
        f"O item usa {len(item.supporting_answer_ids)} answer(s), "
        f"{len(item.supporting_criterion_ids)} criterion/criteria, "
        f"{len(item.supporting_link_ids)} formal link(s) e {len(item.open_gap_ids)} gap(s) aberto(s). "
        f"Sinais de apoio: {', '.join(item.supporting_signals) or 'nenhum'}. "
        f"Sinais contraditorios: {', '.join(item.contradictory_signals) or 'nenhum'}."
    )


def why_not_higher(decision_level: str) -> list[str]:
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


def why_not_lower(item) -> list[str]:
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
