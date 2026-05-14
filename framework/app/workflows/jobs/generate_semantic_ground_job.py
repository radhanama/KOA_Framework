from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.generate_semantic_ground.schemas import (
    GenerateSemanticGroundJobResponse,
    GenerateSemanticGroundRequest,
    SemanticGroundAmbiguity,
    SemanticGroundConditionAssessment,
    SemanticGroundGap,
    SemanticGroundLink,
)
from app.features.generate_semantic_ground.service import GenerateSemanticGroundService
from app.features.knowledge_base.schemas import KnowledgeBaseDocument
from app.features.user_information_needs.service import UserInformationNeedsService
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateSemanticGroundJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_semantic_ground",
        label="Semantic ground",
        summary="Formal grounding connecting bridge, KB, bootstrap, UFO, and evidence.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_semantic_ground")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_ground")

    @property
    def user_information_needs_service(self) -> UserInformationNeedsService:
        from app.factories import get_user_information_needs_service
        return get_user_information_needs_service()

    @property
    def domain_policy_service(self) -> DomainPolicyService:
        from app.factories import get_domain_policy_service
        return get_domain_policy_service()

    @property
    def domain(self) -> GenerateSemanticGroundService:
        return GenerateSemanticGroundService(domain_policy_service=self.domain_policy_service)

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("semantic_requirements_job_id")
            and box.get_ref("semantic_bridge_job_id")
            and box.get_ref("knowledge_base_id")
            and box.get_ref("ontology_bootstrap_job_id")
            and box.get_ref("ufo_projection_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        session = (
            self.user_information_needs_service.get_internal_session(box.session_id)
            if box.session_id
            else None
        )

        semantic_requirements_job = box.get_artifact("extract_semantic_requirements.response")
        if semantic_requirements_job is None:
            raise ValueError("extract_semantic_requirements.response not found in box.")

        semantic_bridge_job = box.get_artifact("generate_semantic_bridge.response")
        if semantic_bridge_job is None:
            raise ValueError("generate_semantic_bridge.response not found in box.")

        knowledge_base = box.get_artifact("generate_knowledge_base.response")
        if knowledge_base is None:
            raise ValueError("generate_knowledge_base.response not found in box.")

        semantic_requirements_payload = read_json(
            Path(semantic_requirements_job.semantic_requirements_path), default={}
        )
        question_frames_by_id = {
            question["question_id"]: question
            for question in semantic_requirements_payload.get("question_frames", [])
        }
        conditions_by_id = {
            condition["condition_id"]: condition
            for condition in semantic_requirements_payload.get("conditions", [])
        }
        ambiguities = [
            SemanticGroundAmbiguity.model_validate(
                {**ambiguity, "source_stage": "semantic_unpacking"}
            )
            for ambiguity in semantic_requirements_payload.get("ambiguities", [])
        ]
        policy_snapshot = self.domain_policy_service.build_snapshot(
            session.clarification_commitments if session is not None else []
        )
        bridge_conditions_by_criterion: dict[str, list] = {}
        for condition in semantic_bridge_job.conditions:
            bridge_conditions_by_criterion.setdefault(condition.criterion_id, []).append(condition)
        evidences_by_criterion: dict[str, list] = {}
        for evidence in knowledge_base.evidences:
            evidences_by_criterion.setdefault(evidence.criterion_id, []).append(evidence)

        condition_assessments: list[SemanticGroundConditionAssessment] = []
        links: list[SemanticGroundLink] = []
        gaps: list[SemanticGroundGap] = []

        for criterion in knowledge_base.criteria:
            question = question_frames_by_id.get(criterion.question_id, {})
            criterion_evidences = evidences_by_criterion.get(criterion.criterion_id, [])
            assessments_for_criterion: list[SemanticGroundConditionAssessment] = []
            for bridge_condition in bridge_conditions_by_criterion.get(criterion.criterion_id, []):
                assessment = self.domain.assess_condition(
                    criterion_id=criterion.criterion_id,
                    bridge_condition=bridge_condition,
                    evidences=criterion_evidences,
                    policy_snapshot=policy_snapshot,
                )
                condition_assessments.append(assessment)
                assessments_for_criterion.append(assessment)

            satisfied = [item.condition_id for item in assessments_for_criterion if item.status == "satisfied"]
            missing = [item.condition_id for item in assessments_for_criterion if item.status == "missing"]
            contradictory = [
                item.condition_id for item in assessments_for_criterion if item.status == "conflicted"
            ]
            grounding_verdict = self.domain.resolve_grounding_verdict(
                assessments_for_criterion, evidence_count=len(criterion_evidences)
            )
            criterion_gaps = self.domain.build_gaps_for_criterion(
                criterion=criterion,
                question=question,
                conditions_by_id=conditions_by_id,
                assessments=assessments_for_criterion,
                evidences=criterion_evidences,
                policy_snapshot=policy_snapshot,
            )
            gaps.extend(criterion_gaps)
            concept_ids = question.get("target_concepts", criterion.target_concepts) or criterion.target_concepts
            links.append(
                SemanticGroundLink(
                    link_id=f"ground:{criterion.criterion_id}",
                    criterion_id=criterion.criterion_id,
                    question_id=criterion.question_id,
                    concept_ids=concept_ids[:6],
                    evidence_ids=[evidence.evidence_id for evidence in criterion_evidences[:5]],
                    support_type="formal_evaluable_grounding",
                    satisfied_condition_ids=satisfied,
                    missing_condition_ids=missing,
                    contradictory_condition_ids=contradictory,
                    grounding_verdict=grounding_verdict,
                    closure_status=self.domain.resolve_closure_status(policy_snapshot, criterion_gaps),
                    gap_ids=[gap.gap_id for gap in criterion_gaps],
                    policy_item_keys=sorted({gap.policy_key for gap in criterion_gaps if gap.policy_key}),
                )
            )

        job_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        semantic_ground_path = job_dir / "semantic_ground.json"
        semantic_ground_prolog_path = job_dir / "semantic_ground.pl"
        semantic_ground_report_path = job_dir / "semantic_ground_report.json"
        notes = [
            "O semantic ground agora avalia condições semânticas explícitas e registra quais condições foram satisfeitas, faltantes ou conflitantes.",
            "Ambiguities from semantic unpacking are propagated here so the user can see which grounding gaps still need clarification.",
        ]

        ontology_bootstrap_job_id = str(box.get_ref("ontology_bootstrap_job_id", ""))
        ufo_projection_job_id = str(box.get_ref("ufo_projection_job_id", ""))
        knowledge_base_id = str(box.get_ref("knowledge_base_id", ""))
        semantic_bridge_job_id = str(box.get_ref("semantic_bridge_job_id", ""))
        semantic_requirements_job_id = str(box.get_ref("semantic_requirements_job_id", ""))

        semantic_ground_payload = {
            "links": [link.model_dump(mode="json") for link in links],
            "condition_assessments": [assessment.model_dump(mode="json") for assessment in condition_assessments],
            "gaps": [gap.model_dump(mode="json") for gap in gaps],
            "ambiguities": [ambiguity.model_dump(mode="json") for ambiguity in ambiguities],
            "policy_snapshot": policy_snapshot.model_dump(mode="json"),
            "bootstrap_job_id": ontology_bootstrap_job_id,
            "ufo_projection_job_id": ufo_projection_job_id,
            "notes": notes,
        }
        write_json(semantic_ground_path, semantic_ground_payload)
        prolog_content = self.domain.build_prolog(links, condition_assessments, gaps, policy_snapshot)
        semantic_ground_prolog_path.write_text(prolog_content, encoding="utf-8")
        semantic_ground_report = {
            "session_id": box.session_id,
            "bootstrap_job_id": ontology_bootstrap_job_id,
            "ufo_projection_job_id": ufo_projection_job_id,
            "knowledge_base_id": knowledge_base_id,
            "semantic_bridge_job_id": semantic_bridge_job_id,
            "semantic_requirements_job_id": semantic_requirements_job_id,
            "link_count": len(links),
            "criteria_covered": sorted({link.criterion_id for link in links}),
            "grounding_verdict_counts": self.domain.count_by_verdict(links),
            "ambiguity_count": len(ambiguities),
            "gap_count": len(gaps),
            "gap_type_counts": self.domain.count_gaps_by_type(gaps),
            "policy_profile_id": policy_snapshot.profile_id,
            "policy_commitments_applied": policy_snapshot.commitments_applied,
            "closure_status": self.domain.resolve_job_closure_status(links),
        }
        write_json(semantic_ground_report_path, semantic_ground_report)

        response = GenerateSemanticGroundJobResponse(
            job_id=job_id,
            status="completed",
            session_id=box.session_id,
            semantic_requirements_job_id=semantic_requirements_job_id,
            semantic_bridge_job_id=semantic_bridge_job_id,
            knowledge_base_id=knowledge_base_id,
            ontology_bootstrap_job_id=ontology_bootstrap_job_id,
            ufo_projection_job_id=ufo_projection_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            semantic_ground_path=str(semantic_ground_path),
            semantic_ground_prolog_path=str(semantic_ground_prolog_path),
            semantic_ground_report_path=str(semantic_ground_report_path),
            link_count=len(links),
            links=links,
            condition_assessments=condition_assessments,
            gaps=gaps,
            ambiguities=ambiguities,
            policy_snapshot=policy_snapshot,
            closure_status=self.domain.resolve_job_closure_status(links),
            semantic_ground_report=semantic_ground_report,
            semantic_ground_prolog_content=prolog_content,
            notes=notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="semantic_ground_job_id",
        )
        box.set_artifact("generate_semantic_ground.response", response)
        box.set_artifact("generate_semantic_ground.job_id", response.job_id)
        box.set_artifact("generate_semantic_ground.links", response.links)
        box.set_artifact("generate_semantic_ground.artifact_directory", response.artifact_directory)
        return box

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: GenerateSemanticGroundRequest) -> GenerateSemanticGroundJobResponse:
        from app.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse
        from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
        from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse

        def _load_json_artifact(base_dir: Path, job_id: str, preferred_names: tuple[str, ...]) -> dict | None:
            data = get_artifact_store().load_by_job_id(job_id)
            if data is not None:
                return data
            job_dir = base_dir / job_id
            for filename in preferred_names:
                candidate = job_dir / filename
                if candidate.exists():
                    return read_json(candidate, {})
            return None

        store = get_artifact_store()

        data = _load_json_artifact(
            ARTIFACTS_DIR / "extract_semantic_requirements",
            request.semantic_requirements_job_id,
            ("semantic_requirements.json", "job.json"),
        )
        if data is not None:
            sem_resp = SemanticRequirementsJobResponse.model_validate(data)
        else:
            raise ValueError(f"Semantic requirements job '{request.semantic_requirements_job_id}' not found.")

        data = _load_json_artifact(
            ARTIFACTS_DIR / "generate_semantic_bridge",
            request.semantic_bridge_job_id,
            ("semantic_bridge.json", "job.json"),
        )
        if data is not None:
            bridge_resp = SemanticBridgeJobResponse.model_validate(data)
        else:
            raise ValueError(f"Semantic bridge job '{request.semantic_bridge_job_id}' not found.")

        data = _load_json_artifact(
            ARTIFACTS_DIR / "generate_knowledge_base",
            request.knowledge_base_id,
            ("job.json",),
        )
        if data is not None:
            kb_resp = GenerateKnowledgeBaseJobResponse.model_validate(data)
        else:
            kb_path = ARTIFACTS_DIR / "knowledge_base" / request.knowledge_base_id / "knowledge_base.json"
            if not kb_path.exists():
                raise ValueError(f"Knowledge base '{request.knowledge_base_id}' not found.")
            kb_doc = KnowledgeBaseDocument.model_validate(read_json(kb_path, {}))
            kb_resp = GenerateKnowledgeBaseJobResponse(
                job_id=request.knowledge_base_id,
                status="completed",
                onboarding_job_id=kb_doc.manifest.onboarding_job_id,
                semantic_bridge_job_id=kb_doc.manifest.semantic_bridge_job_id,
                semantic_requirements_job_id=kb_doc.manifest.semantic_requirements_job_id,
                created_at=kb_doc.manifest.created_at,
                completed_at=kb_doc.manifest.created_at,
                artifact_directory=kb_doc.manifest.artifact_directory,
                knowledge_base_id=kb_doc.manifest.knowledge_base_id,
                knowledge_base_path=kb_doc.manifest.knowledge_base_path,
                contract_count=kb_doc.manifest.contract_count,
                criterion_count=kb_doc.manifest.criterion_count,
                evidence_count=kb_doc.manifest.evidence_count,
                manifest=kb_doc.manifest,
                contracts=kb_doc.contracts,
                criteria=kb_doc.criteria,
                evidences=kb_doc.evidences,
                notes=kb_doc.notes,
            )
        box = PipelineBox()
        box.session_id = request.session_id
        box.set_artifact("extract_semantic_requirements.response", sem_resp)
        box.set_artifact("generate_semantic_bridge.response", bridge_resp)
        box.set_artifact("generate_knowledge_base.response", kb_resp)
        box.set_ref("semantic_requirements_job_id", request.semantic_requirements_job_id)
        box.set_ref("semantic_bridge_job_id", request.semantic_bridge_job_id)
        box.set_ref("knowledge_base_id", request.knowledge_base_id)
        box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
        box.set_ref("ufo_projection_job_id", request.ufo_projection_job_id)
        self.execute(box)
        response = box.get_artifact("generate_semantic_ground.response")
        if not isinstance(response, GenerateSemanticGroundJobResponse):
            raise ValueError("Job did not produce a GenerateSemanticGroundJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateSemanticGroundJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateSemanticGroundJobResponse.model_validate(data)
        for filename in ("semantic_ground.json", "job.json"):
            path = self.jobs_dir / job_id / filename
            if path.exists():
                return GenerateSemanticGroundJobResponse.model_validate(read_json(path, {}))
        return None
