from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.generate_answers.schemas import GenerateAnswersJobResponse
from koa.features.generate_decision_explanations.schemas import (
    DecisionExplanationEvidenceArtifact,
    DecisionItemExplanationArtifact,
    GenerateDecisionExplanationsJobResponse,
    GenerateDecisionExplanationsRequest,
)
from koa.features.generate_decision_explanations import service as generate_decision_explanations_service
from koa.features.generate_decision_list import service as generate_decision_list_service
from koa.features.generate_answers import service as generate_answers_service
from koa.features.generate_semantic_ground import service as generate_semantic_ground_service
from koa.features.generate_decision_list.schemas import GenerateDecisionListJobResponse
from koa.features.generate_semantic_ground.schemas import GenerateSemanticGroundJobResponse
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateDecisionExplanationsJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_decision_explanations",
        label="Alternative explanations",
        summary="Per-item KOA explanations linking evidence, criteria, grounding, and alternatives.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_decision_explanations")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_decision_explanations")

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.get_ref("decision_list_job_id")
            and box.get_ref("answers_job_id")
            and box.get_ref("semantic_ground_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        decision_list_job = box.get_artifact("generate_decision_list.response")
        if decision_list_job is None:
            raise ValueError("generate_decision_list.response not found in box.")

        answers_job = box.get_artifact("generate_answers.response")
        if answers_job is None:
            raise ValueError("generate_answers.response not found in box.")

        semantic_ground_job = box.get_artifact("generate_semantic_ground.response")
        if semantic_ground_job is None:
            raise ValueError("generate_semantic_ground.response not found in box.")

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
                    short_explanation=generate_decision_explanations_service.build_short_explanation(item),
                    technical_explanation=generate_decision_explanations_service.build_technical_explanation(item),
                    supporting_answer_ids=item.supporting_answer_ids,
                    supporting_criterion_ids=item.supporting_criterion_ids,
                    supporting_evidences=evidence_refs[:6],
                    why_not_higher=generate_decision_explanations_service.why_not_higher(item.decision_level),
                    why_not_lower=generate_decision_explanations_service.why_not_lower(item),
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
                "decision_list_job_id": str(box.get_ref("decision_list_job_id", "")),
                "answers_job_id": str(box.get_ref("answers_job_id", "")),
                "semantic_ground_job_id": str(box.get_ref("semantic_ground_job_id", "")),
                "explanations": [item.model_dump(mode="json") for item in explanations],
                "notes": notes,
            },
        )

        response = GenerateDecisionExplanationsJobResponse(
            job_id=job_id,
            status="completed",
            decision_list_job_id=str(box.get_ref("decision_list_job_id", "")),
            answers_job_id=str(box.get_ref("answers_job_id", "")),
            semantic_ground_job_id=str(box.get_ref("semantic_ground_job_id", "")),
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            decision_explanations_path=str(decision_explanations_path),
            explanation_count=len(explanations),
            explanations=explanations,
            notes=notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="decision_explanations_job_id",
        )
        box.set_artifact("generate_decision_explanations.response", response)
        box.set_artifact("generate_decision_explanations.job_id", response.job_id)
        return box

    def start_job(self, request: GenerateDecisionExplanationsRequest) -> GenerateDecisionExplanationsJobResponse:
        store = get_artifact_store()

        data = store.load_by_job_id(request.decision_list_job_id)
        if data is not None:
            list_resp = GenerateDecisionListJobResponse.model_validate(data)
        else:
            list_resp = generate_decision_list_service.get_job(request.decision_list_job_id)
            if list_resp is None:
                raise ValueError(f"Decision list job '{request.decision_list_job_id}' was not found.")

        data = store.load_by_job_id(request.answers_job_id)
        if data is not None:
            answers_resp = GenerateAnswersJobResponse.model_validate(data)
        else:
            answers_resp = generate_answers_service.get_job(request.answers_job_id)
            if answers_resp is None:
                raise ValueError(f"Answers job '{request.answers_job_id}' was not found.")

        data = store.load_by_job_id(request.semantic_ground_job_id)
        if data is not None:
            ground_resp = GenerateSemanticGroundJobResponse.model_validate(data)
        else:
            ground_resp = generate_semantic_ground_service.get_job(request.semantic_ground_job_id)
            if ground_resp is None:
                raise ValueError(f"Semantic ground job '{request.semantic_ground_job_id}' was not found.")

        box = PipelineBox()
        box.set_artifact("generate_decision_list.response", list_resp)
        box.set_ref("decision_list_job_id", request.decision_list_job_id)
        box.set_artifact("generate_answers.response", answers_resp)
        box.set_ref("answers_job_id", request.answers_job_id)
        box.set_artifact("generate_semantic_ground.response", ground_resp)
        box.set_ref("semantic_ground_job_id", request.semantic_ground_job_id)

        self.execute(box)
        response = box.get_artifact("generate_decision_explanations.response")
        if not isinstance(response, GenerateDecisionExplanationsJobResponse):
            raise ValueError("Job did not produce a GenerateDecisionExplanationsJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateDecisionExplanationsJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDecisionExplanationsJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateDecisionExplanationsJobResponse.model_validate(read_json(path, {}))
