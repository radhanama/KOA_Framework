from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.epistemic_clarification_cycle.schemas import (
    ClarificationCycleJobResponse,
    ClarificationCycleRequest,
    ClarificationPrompt,
)
from koa.features.epistemic_clarification_cycle import service as epistemic_clarification_cycle_service
from koa.features.extract_semantic_requirements import service as extract_semantic_requirements_service
from koa.features.generate_semantic_ground import service as generate_semantic_ground_service
from koa.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse
from koa.features.generate_semantic_ground.schemas import GenerateSemanticGroundJobResponse
from koa.features.user_information_needs.schemas import ClarificationCommitmentCreateRequest
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


def _user_info():
    from koa.factories import get_user_information_needs_service
    return get_user_information_needs_service()


def _domain_policy():
    from koa.factories import get_domain_policy_service
    return get_domain_policy_service()


class EpistemicClarificationCycleJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="epistemic_clarification_cycle",
        label="Clarifications",
        summary="Human-in-the-loop disambiguation prompts. The pipeline pauses while any prompt is open.",
        description=(
            "Surfaces ambiguities found while grounding the knowledge base as "
            "multiple-choice prompts for a human reviewer. The pipeline pauses "
            "until every open prompt is answered, then folds the answers back "
            "into the formal grounding."
        ),
        inputs=["Semantic ground + knowledge base", "Detected ambiguities / open questions"],
        outputs=["Human clarification commitments (resolved ambiguities)"],
        role="interactive",
        pauses_pipeline=True,
        automated=False,
    )

    def __init__(self) -> None:
        super().__init__("epistemic_clarification_cycle")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "epistemic_clarification_cycle")

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("semantic_requirements_job_id")
            and box.get_ref("semantic_ground_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        session_id = box.session_id or ""

        session = _user_info().get_internal_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")

        requirements_job = box.get_artifact("extract_semantic_requirements.response")
        if requirements_job is None:
            raise ValueError("extract_semantic_requirements.response not found in box.")

        ground_job = box.get_artifact("generate_semantic_ground.response")
        if ground_job is None:
            raise ValueError("generate_semantic_ground.response not found in box.")

        requirements_payload = read_json(Path(requirements_job.semantic_requirements_path), default={})
        prompts: list[ClarificationPrompt] = []
        commitments_by_question = {
            commitment.question: commitment
            for commitment in session.clarification_commitments
        }

        for ambiguity in requirements_payload.get("ambiguities", []):
            question = str(ambiguity.get("question", "")).strip()
            commitment = commitments_by_question.get(question)
            llm_resolution = epistemic_clarification_cycle_service.attempt_llm_ambiguity_resolution(
                session=session,
                ambiguity=ambiguity,
            )
            if llm_resolution is not None and commitment is None:
                session_state = _user_info().save_clarification_commitment(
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

            prompt = epistemic_clarification_cycle_service.to_prompt(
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
            prompt = epistemic_clarification_cycle_service.to_prompt(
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
                _domain_policy().build_resolution(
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
            llm_resolution = epistemic_clarification_cycle_service.attempt_llm_resolution(
                session=session,
                gap=gap,
                resolution=resolution,
            )
            if llm_resolution is not None:
                if commitment is None:
                    session_state = _user_info().save_clarification_commitment(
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
            "session_id": session_id,
            "semantic_requirements_job_id": str(box.get_ref("semantic_requirements_job_id", "")),
            "semantic_ground_job_id": str(box.get_ref("semantic_ground_job_id", "")),
            "prompts": [prompt.model_dump(mode="json") for prompt in prompts],
            "notes": notes,
        }
        write_json(clarification_cycle_path, payload_dict)

        response = ClarificationCycleJobResponse(
            job_id=job_id,
            status="completed",
            session_id=session_id,
            semantic_requirements_job_id=str(box.get_ref("semantic_requirements_job_id", "")),
            semantic_ground_job_id=str(box.get_ref("semantic_ground_job_id", "")),
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            clarification_cycle_path=str(clarification_cycle_path),
            prompt_count=len(prompts),
            resolved_prompt_count=sum(1 for prompt in prompts if prompt.status == "resolved"),
            prompts=prompts,
            notes=notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="clarification_cycle_job_id",
        )
        box.set_artifact("epistemic_clarification_cycle.response", response)
        box.set_artifact("epistemic_clarification_cycle.job_id", response.job_id)
        return box

    def start_job(self, request: ClarificationCycleRequest) -> ClarificationCycleJobResponse:
        store = get_artifact_store()

        data = store.load_by_job_id(request.semantic_requirements_job_id)
        if data is not None:
            req_resp = SemanticRequirementsJobResponse.model_validate(data)
        else:
            req_resp = extract_semantic_requirements_service.get_job(
                request.semantic_requirements_job_id
            )
            if req_resp is None:
                raise ValueError(f"Semantic requirements job '{request.semantic_requirements_job_id}' was not found.")

        data = store.load_by_job_id(request.semantic_ground_job_id)
        if data is not None:
            ground_resp = GenerateSemanticGroundJobResponse.model_validate(data)
        else:
            ground_resp = generate_semantic_ground_service.get_job(
                request.semantic_ground_job_id
            )
            if ground_resp is None:
                raise ValueError(f"Semantic ground job '{request.semantic_ground_job_id}' was not found.")

        box = PipelineBox()
        box.session_id = request.session_id
        box.set_artifact("extract_semantic_requirements.response", req_resp)
        box.set_ref("semantic_requirements_job_id", request.semantic_requirements_job_id)
        box.set_artifact("generate_semantic_ground.response", ground_resp)
        box.set_ref("semantic_ground_job_id", request.semantic_ground_job_id)

        self.execute(box)
        response = box.get_artifact("epistemic_clarification_cycle.response")
        if not isinstance(response, ClarificationCycleJobResponse):
            raise ValueError("Job did not produce a ClarificationCycleJobResponse.")
        return response

    def get_job(self, job_id: str) -> ClarificationCycleJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return ClarificationCycleJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return ClarificationCycleJobResponse.model_validate(read_json(path, {}))
