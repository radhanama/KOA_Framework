from __future__ import annotations

import json
from uuid import uuid4

from app.features.answer_enhancer.service import AnswerEnhancerService
from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.features.epistemic_clarification_cycle.schemas import (
    ClarificationCycleJobResponse,
    ClarificationPrompt,
)
from app.features.user_information_needs.service import UserInformationNeedsService


class EpistemicClarificationCycleService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        extract_semantic_requirements_service: ExtractSemanticRequirementsService,
        generate_semantic_ground_service: GenerateSemanticGroundService,
        domain_policy_service: DomainPolicyService,
        answer_enhancer_service: AnswerEnhancerService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.extract_semantic_requirements_service = extract_semantic_requirements_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.domain_policy_service = domain_policy_service
        self.answer_enhancer_service = answer_enhancer_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "epistemic_clarification_cycle")

    def get_job(self, job_id: str) -> ClarificationCycleJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return ClarificationCycleJobResponse.model_validate(data)
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return ClarificationCycleJobResponse.model_validate(payload)

    def _to_prompt(
        self,
        ambiguity: dict,
        *,
        source_stage: str,
        commitments_by_question: dict[str, object],
        allow_user_clarifications: bool,
    ) -> ClarificationPrompt:
        question = str(ambiguity.get("question", "")).strip()
        commitment = commitments_by_question.get(question)
        return ClarificationPrompt(
            prompt_id=str(ambiguity.get("ambiguity_id", uuid4())),
            category=str(ambiguity.get("category", "semantic_ambiguity")),
            question=question,
            why_ambiguous=str(ambiguity.get("why_ambiguous", "")).strip(),
            options=[str(item).strip() for item in ambiguity.get("options", []) if str(item).strip()],
            recommended_option=str(ambiguity.get("recommended_option", "")).strip() or None,
            source_stage=source_stage,
            policy_key=str(ambiguity.get("policy_key", "")).strip() or None,
            formal_rule=str(ambiguity.get("formal_rule", "")).strip() or None,
            affected_stages=[str(item).strip() for item in ambiguity.get("affected_stages", []) if str(item).strip()],
            expected_after_state=str(ambiguity.get("expected_after_state", "")).strip() or None,
            status=(
                "resolved"
                if commitment is not None
                else "open"
                if allow_user_clarifications
                else "suppressed"
            ),
            resolved_by_commitment_id=getattr(commitment, "commitment_id", None),
            resolution_source="human_commitment" if commitment is not None else None,
            resolution_summary=(
                None
                if allow_user_clarifications or commitment is not None
                else "Prompt suppressed because the session is configured not to ask the user for clarification."
            ),
        )

    def _attempt_llm_resolution(self, *, session, gap, resolution) -> dict | None:
        if not session.has_api_key or not gap.suggested_options:
            return None
        if gap.policy_key == "conflict_resolution_priority":
            return None
        prompt = json.dumps(
            {
                "instruction": (
                    "You are resolving a semantic clarification gap for a contract-analysis framework. "
                    "Choose one option only if the recommendation is strongly supported by the gap description "
                    "and expected outcome. Do not choose options that mean asking the human user; leave those "
                    "unresolved by returning a confidence below 0.8. Return strict JSON with keys "
                    "selected_option, confidence, rationale. Write the rationale in Portuguese."
                ),
                "gap": {
                    "gap_id": gap.gap_id,
                    "gap_type": gap.gap_type,
                    "description": gap.description,
                    "why_it_blocks_closure": gap.why_it_blocks_closure,
                    "question": gap.suggested_question,
                    "options": list(gap.suggested_options),
                    "recommended_option": gap.recommended_option,
                    "expected_after_state": gap.expected_after_state,
                    "formal_rule": resolution.formal_rule if resolution else None,
                },
            },
            ensure_ascii=False,
        )
        try:
            raw_payload, _model = self.answer_enhancer_service.generate_json(
                provider=session.provider,
                api_key=session.api_key,
                preferred_model=session.llm_model,
                prompt=prompt,
            )
            parsed = self._safe_parse_json(raw_payload)
            selected_option = str(parsed.get("selected_option", "")).strip()
            confidence = float(parsed.get("confidence", 0.0) or 0.0)
            rationale = str(parsed.get("rationale", "")).strip()
            if self._requires_human_confirmation(selected_option):
                return None
            if selected_option not in gap.suggested_options or confidence < 0.8:
                return None
            return {
                "selected_option": selected_option,
                "confidence": confidence,
                "rationale": rationale or "Resolvido automaticamente pela LLM porque a opção estava fortemente apoiada pelo contexto da lacuna.",
            }
        except Exception:
            return None

    def _attempt_llm_ambiguity_resolution(self, *, session, ambiguity: dict) -> dict | None:
        options = [str(item).strip() for item in ambiguity.get("options", []) if str(item).strip()]
        if not session.has_api_key or not options:
            return None
        prompt = json.dumps(
            {
                "instruction": (
                    "Voce esta resolvendo uma ambiguidade semantica em um framework de analise contratual. "
                    "Escolha uma opcao apenas se ela estiver fortemente apoiada pela descricao da ambiguidade "
                    "e pelo contexto do caso. Se a opcao significar perguntar ao humano, ou se faltar contexto, "
                    "retorne confidence abaixo de 0.8. Retorne JSON estrito com selected_option, confidence e rationale. "
                    "Escreva a justificativa em portugues."
                ),
                "ambiguity": {
                    "ambiguity_id": ambiguity.get("ambiguity_id"),
                    "category": ambiguity.get("category"),
                    "question": ambiguity.get("question"),
                    "why_ambiguous": ambiguity.get("why_ambiguous"),
                    "options": options,
                    "recommended_option": ambiguity.get("recommended_option"),
                },
            },
            ensure_ascii=False,
        )
        try:
            raw_payload, _model = self.answer_enhancer_service.generate_json(
                provider=session.provider,
                api_key=session.api_key,
                preferred_model=session.llm_model,
                prompt=prompt,
            )
            parsed = self._safe_parse_json(raw_payload)
            selected_option = str(parsed.get("selected_option", "")).strip()
            confidence = float(parsed.get("confidence", 0.0) or 0.0)
            rationale = str(parsed.get("rationale", "")).strip()
            if self._requires_human_confirmation(selected_option):
                return None
            if selected_option not in options or confidence < 0.8:
                return None
            return {
                "selected_option": selected_option,
                "confidence": confidence,
                "rationale": rationale or "Resolvido automaticamente pela LLM com alta confianca.",
            }
        except Exception:
            return None

    def _requires_human_confirmation(self, selected_option: str) -> bool:
        normalized = selected_option.strip().lower()
        return any(
            marker in normalized
            for marker in (
                "request_human",
                "human_confirmation",
                "ask_user",
                "review_required",
                "confirmacao_humana",
                "perguntar_ao_usuario",
                "perguntar ao usuario",
                "perguntar ao humano",
            )
        )

    def _safe_parse_json(self, raw_payload: str) -> dict:
        normalized = raw_payload.strip()
        if normalized.startswith("```"):
            normalized = normalized.split("\n", 1)[1].rsplit("```", 1)[0].strip()
        return json.loads(normalized)
