from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

from app.features.answer_enhancer.service import AnswerEnhancerService
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.features.epistemic_clarification_cycle.schemas import (
    ClarificationCycleJobResponse,
    ClarificationCycleRequest,
    ClarificationPrompt,
)
from app.features.user_information_needs.schemas import ClarificationCommitmentCreateRequest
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

    def start_job(self, payload: ClarificationCycleRequest) -> ClarificationCycleJobResponse:
        session = self.user_information_needs_service.get_internal_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")
        requirements_job = self.extract_semantic_requirements_service.get_job(payload.semantic_requirements_job_id)
        if requirements_job is None:
            raise ValueError(
                f"Semantic requirements job '{payload.semantic_requirements_job_id}' was not found."
            )
        ground_job = self.generate_semantic_ground_service.get_job(payload.semantic_ground_job_id)
        if ground_job is None:
            raise ValueError(
                f"Semantic ground job '{payload.semantic_ground_job_id}' was not found."
            )

        requirements_payload = read_json(Path(requirements_job.semantic_requirements_path), default={})
        prompts: list[ClarificationPrompt] = []
        commitments_by_question = {
            commitment.question: commitment
            for commitment in session.clarification_commitments
        }

        for ambiguity in requirements_payload.get("ambiguities", []):
            question = str(ambiguity.get("question", "")).strip()
            commitment = commitments_by_question.get(question)
            llm_resolution = self._attempt_llm_ambiguity_resolution(
                session=session,
                ambiguity=ambiguity,
            )
            if llm_resolution is not None and commitment is None:
                session_state = self.user_information_needs_service.save_clarification_commitment(
                    ClarificationCommitmentCreateRequest(
                        session_id=session.session_id,
                        category=str(ambiguity.get("category", "semantic_ambiguity")),
                        question=question,
                        selected_option=llm_resolution["selected_option"],
                        rationale=llm_resolution["rationale"],
                        source_stage="semantic_unpacking",
                        policy_key=str(ambiguity.get("policy_key", "")).strip() or None,
                        formal_rule=str(ambiguity.get("formal_rule", "")).strip() or None,
                        affected_stages=[
                            str(item).strip()
                            for item in ambiguity.get(
                                "affected_stages",
                                ["extract_semantic_requirements", "generate_semantic_bridge"],
                            )
                            if str(item).strip()
                        ],
                        expected_after_state=str(
                            ambiguity.get(
                                "expected_after_state",
                                "As camadas semanticas podem ser rerodadas com o compromisso explicitado.",
                            )
                        ),
                    )
                )
                commitment = next(
                    (
                        item
                        for item in session_state.clarification_commitments
                        if item.question == question
                    ),
                    None,
                )
                commitments_by_question[question] = commitment

            prompt = self._to_prompt(
                ambiguity,
                source_stage="semantic_unpacking",
                commitments_by_question=commitments_by_question,
                allow_user_clarifications=session.allow_user_clarifications,
            )
            if llm_resolution is not None:
                prompt.status = "resolved"
                prompt.resolution_source = "llm_auto_resolution"
                prompt.resolution_summary = llm_resolution["rationale"]
                prompt.resolved_by_commitment_id = getattr(commitment, "commitment_id", None)
            prompts.append(prompt)

        for ambiguity in ground_job.ambiguities:
            prompt = self._to_prompt(
                ambiguity.model_dump(mode="json"),
                source_stage=ambiguity.source_stage,
                commitments_by_question=commitments_by_question,
                allow_user_clarifications=session.allow_user_clarifications,
            )
            if not any(existing.question == prompt.question for existing in prompts):
                prompts.append(prompt)

        for gap in ground_job.gaps:
            if not gap.needs_user_input or not gap.suggested_question:
                continue
            if any(existing.question == gap.suggested_question for existing in prompts):
                continue
            resolution = (
                self.domain_policy_service.build_resolution(
                    policy_key=gap.policy_key or "ad_hoc_resolution",
                    selected_option=gap.recommended_option or (gap.suggested_options[0] if gap.suggested_options else "review_required"),
                    affected_stages=gap.affected_stages,
                    expected_after_state=gap.expected_after_state or "The affected formal layers can be rerun with an explicit semantic commitment.",
                    metadata={"gap_id": gap.gap_id, "criterion_id": gap.criterion_id},
                )
                if gap.policy_key
                else None
            )
            commitment = commitments_by_question.get(gap.suggested_question)
            llm_resolution = self._attempt_llm_resolution(
                session=session,
                gap=gap,
                resolution=resolution,
            )
            if llm_resolution is not None:
                if commitment is None:
                    session_state = self.user_information_needs_service.save_clarification_commitment(
                        ClarificationCommitmentCreateRequest(
                            session_id=session.session_id,
                            category=gap.gap_type,
                            question=gap.suggested_question,
                            selected_option=llm_resolution["selected_option"],
                            rationale=llm_resolution["rationale"],
                            source_stage="semantic_ground",
                            policy_key=gap.policy_key,
                            formal_rule=resolution.formal_rule if resolution else None,
                            affected_stages=list(gap.affected_stages),
                            expected_after_state=gap.expected_after_state,
                        )
                    )
                    commitment = next(
                        (
                            item
                            for item in session_state.clarification_commitments
                            if item.question == gap.suggested_question
                        ),
                        None,
                    )
                    commitments_by_question[gap.suggested_question] = commitment

                prompts.append(
                    ClarificationPrompt(
                        prompt_id=gap.gap_id,
                        category=gap.gap_type,
                        question=gap.suggested_question,
                        why_ambiguous=gap.why_it_blocks_closure,
                        options=list(gap.suggested_options),
                        recommended_option=gap.recommended_option,
                        source_stage="semantic_ground",
                        policy_key=gap.policy_key,
                        formal_rule=resolution.formal_rule if resolution else None,
                        affected_stages=list(gap.affected_stages),
                        expected_after_state=gap.expected_after_state,
                        status="resolved",
                        resolved_by_commitment_id=getattr(commitment, "commitment_id", None),
                        resolution_source="llm_auto_resolution",
                        resolution_summary=llm_resolution["rationale"],
                    )
                )
                continue

            prompts.append(
                ClarificationPrompt(
                    prompt_id=gap.gap_id,
                    category=gap.gap_type,
                    question=gap.suggested_question,
                    why_ambiguous=gap.why_it_blocks_closure,
                    options=list(gap.suggested_options),
                    recommended_option=gap.recommended_option,
                    source_stage="semantic_ground",
                    policy_key=gap.policy_key,
                    formal_rule=resolution.formal_rule if resolution else None,
                    affected_stages=list(gap.affected_stages),
                    expected_after_state=gap.expected_after_state,
                    status=(
                        "resolved"
                        if commitment is not None
                        else "open"
                        if session.allow_user_clarifications
                        else "suppressed"
                    ),
                    resolved_by_commitment_id=getattr(commitment, "commitment_id", None),
                    resolution_source=None if commitment is None else "human_commitment",
                    resolution_summary=(
                        None
                        if session.allow_user_clarifications or commitment is not None
                        else "Prompt suppressed because the session is configured not to ask the user for clarification."
                    ),
                )
            )

        job_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        clarification_cycle_path = job_dir / "clarification_cycle.json"
        notes = [
            "This stage turns semantic ambiguities into persisted clarification prompts that can be answered and reused in later reruns.",
            "A resolved clarification is stored at the session level so later unpacking and grounding stages can treat it as an explicit semantic commitment.",
        ]
        payload_dict = {
            "session_id": payload.session_id,
            "semantic_requirements_job_id": payload.semantic_requirements_job_id,
            "semantic_ground_job_id": payload.semantic_ground_job_id,
            "prompts": [prompt.model_dump(mode="json") for prompt in prompts],
            "notes": notes,
        }
        write_json(clarification_cycle_path, payload_dict)

        response = ClarificationCycleJobResponse(
            job_id=job_id,
            status="completed",
            session_id=payload.session_id,
            semantic_requirements_job_id=payload.semantic_requirements_job_id,
            semantic_ground_job_id=payload.semantic_ground_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            clarification_cycle_path=str(clarification_cycle_path),
            prompt_count=len(prompts),
            resolved_prompt_count=sum(1 for prompt in prompts if prompt.status == "resolved"),
            prompts=prompts,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> ClarificationCycleJobResponse | None:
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
