from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.domain_policy.service import DomainPolicyService
from app.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.generate_semantic_ground.service import GenerateSemanticGroundService
from app.epistemic_clarification_cycle.schemas import (
    ClarificationCycleJobResponse,
    ClarificationCycleRequest,
    ClarificationPrompt,
)
from app.user_information_needs.service import UserInformationNeedsService


class EpistemicClarificationCycleService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        extract_semantic_requirements_service: ExtractSemanticRequirementsService,
        generate_semantic_ground_service: GenerateSemanticGroundService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.extract_semantic_requirements_service = extract_semantic_requirements_service
        self.generate_semantic_ground_service = generate_semantic_ground_service
        self.domain_policy_service = domain_policy_service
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
            prompt = self._to_prompt(ambiguity, source_stage="semantic_unpacking", commitments_by_question=commitments_by_question)
            prompts.append(prompt)

        for ambiguity in ground_job.ambiguities:
            prompt = self._to_prompt(
                ambiguity.model_dump(mode="json"),
                source_stage=ambiguity.source_stage,
                commitments_by_question=commitments_by_question,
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
                    status="resolved" if commitment is not None else "open",
                    resolved_by_commitment_id=getattr(commitment, "commitment_id", None),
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
            status="resolved" if commitment is not None else "open",
            resolved_by_commitment_id=getattr(commitment, "commitment_id", None),
        )
