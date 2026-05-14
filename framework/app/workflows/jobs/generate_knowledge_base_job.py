from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from app.core.artifact_store import get_artifact_store
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.generate_knowledge_base.schemas import (
    GenerateKnowledgeBaseJobResponse,
    GenerateKnowledgeBaseRequest,
)
from app.features.generate_knowledge_base.service import GenerateKnowledgeBaseService
from app.features.knowledge_base.schemas import (
    KnowledgeBaseDocument,
    KnowledgeBaseManifest,
)
from app.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateKnowledgeBaseJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_knowledge_base",
        label="Knowledge base",
        summary="Contracts, criteria, and evidence consolidated into one KB.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("generate_knowledge_base")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_knowledge_base")
        self.knowledge_bases_dir = ensure_directory(ARTIFACTS_DIR / "knowledge_base")

    def _build_domain(self, box: PipelineBox) -> GenerateKnowledgeBaseService:
        """Build the service with case-specific stopwords and clause markers
        from the Box. Empty defaults → framework remains domain-agnostic."""
        extra_terms = box.artifacts.get("generic_terms")
        clause_markers = box.artifacts.get("clause_title_markers")
        return GenerateKnowledgeBaseService(
            extra_generic_terms=frozenset(extra_terms) if extra_terms else None,
            clause_title_markers=tuple(clause_markers) if clause_markers else None,
        )

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.get_ref("onboarding_job_id")
            and box.get_ref("semantic_bridge_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        onboarding_job = (
            box.get_artifact("execute_onboarding_governed.response")
            or box.get_artifact("execute_onboarding.response")
        )
        if onboarding_job is None:
            raise ValueError("No onboarding response found in box.")

        semantic_bridge_job = box.get_artifact("generate_semantic_bridge.response")
        if semantic_bridge_job is None:
            raise ValueError("generate_semantic_bridge.response not found in box.")

        domain = self._build_domain(box)
        contracts = domain.onboarding_adapter.load_contracts(onboarding_job)
        criteria = domain.semantic_bridge_adapter.load_criteria(semantic_bridge_job)
        evidences = domain.build_evidences(onboarding_job=onboarding_job, criteria=criteria)

        criteria_by_id = {criterion.criterion_id: criterion for criterion in criteria}
        contracts_by_id = {contract.contract_id: contract for contract in contracts}
        for evidence in evidences:
            criterion = criteria_by_id[evidence.criterion_id]
            contract = contracts_by_id[evidence.contract_id]
            criterion.evidence_count += 1
            if evidence.contract_id not in criterion.contract_ids:
                criterion.contract_ids.append(evidence.contract_id)
            if evidence.criterion_id not in contract.matched_criteria:
                contract.matched_criteria.append(evidence.criterion_id)

        job_id = str(uuid4())
        knowledge_base_id = job_id
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        knowledge_base_dir = ensure_directory(self.knowledge_bases_dir / knowledge_base_id)
        knowledge_base_path = knowledge_base_dir / "knowledge_base.json"

        notes = [
            "A base de conhecimento consolida contratos, criterios e evidencias em um documento JSON persistido.",
            "O matching de evidencias agora usa os termos do bridge, aliases, conceitos alvo e condicoes formais extraidas do user need e dos artefatos formais.",
        ]
        onboarding_job_id = str(box.get_ref("onboarding_job_id", ""))
        semantic_bridge_job_id = str(box.get_ref("semantic_bridge_job_id", ""))
        manifest = KnowledgeBaseManifest(
            knowledge_base_id=knowledge_base_id,
            created_at=created_at,
            onboarding_job_id=onboarding_job_id,
            semantic_bridge_job_id=semantic_bridge_job_id,
            semantic_requirements_job_id=semantic_bridge_job.semantic_requirements_job_id,
            contract_count=len(contracts),
            criterion_count=len(criteria),
            evidence_count=len(evidences),
            adapter_ids=[
                domain.onboarding_adapter.adapter_id,
                domain.semantic_bridge_adapter.adapter_id,
            ],
            artifact_directory=str(knowledge_base_dir),
            knowledge_base_path=str(knowledge_base_path),
        )
        knowledge_base = KnowledgeBaseDocument(
            manifest=manifest,
            contracts=contracts,
            criteria=criteria,
            evidences=evidences,
            notes=notes,
        )
        write_json(knowledge_base_path, knowledge_base.model_dump(mode="json"))

        response = GenerateKnowledgeBaseJobResponse(
            job_id=job_id,
            status="completed",
            onboarding_job_id=onboarding_job_id,
            semantic_bridge_job_id=semantic_bridge_job_id,
            semantic_requirements_job_id=semantic_bridge_job.semantic_requirements_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            knowledge_base_id=knowledge_base_id,
            knowledge_base_path=str(knowledge_base_path),
            contract_count=len(contracts),
            criterion_count=len(criteria),
            evidence_count=len(evidences),
            manifest=manifest,
            contracts=contracts,
            criteria=criteria,
            evidences=evidences,
            notes=notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="knowledge_base_job_id",
        )
        box.set_ref("knowledge_base_id", response.knowledge_base_id)
        box.set_artifact("generate_knowledge_base.response", response)
        box.set_artifact("generate_knowledge_base.job_id", response.job_id)
        box.set_artifact("generate_knowledge_base.knowledge_base_id", response.knowledge_base_id)
        box.set_artifact("generate_knowledge_base.artifact_directory", response.artifact_directory)

        return box

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: GenerateKnowledgeBaseRequest) -> GenerateKnowledgeBaseJobResponse:
        from app.features.execute_onboarding.schemas import OnboardingJobResponse
        from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse

        store = get_artifact_store()

        data = store.load_by_job_id(request.onboarding_job_id)
        if data is not None:
            onboarding_resp = OnboardingJobResponse.model_validate(data)
        else:
            onboarding_path = ARTIFACTS_DIR / "execute_onboarding" / request.onboarding_job_id / "job.json"
            if not onboarding_path.exists():
                raise ValueError(f"Onboarding job '{request.onboarding_job_id}' not found.")
            onboarding_resp = OnboardingJobResponse.model_validate(read_json(onboarding_path, {}))

        data = store.load_by_job_id(request.semantic_bridge_job_id)
        if data is not None:
            bridge_resp = SemanticBridgeJobResponse.model_validate(data)
        else:
            bridge_path = ARTIFACTS_DIR / "generate_semantic_bridge" / request.semantic_bridge_job_id / "job.json"
            if not bridge_path.exists():
                raise ValueError(f"Semantic bridge job '{request.semantic_bridge_job_id}' not found.")
            bridge_resp = SemanticBridgeJobResponse.model_validate(read_json(bridge_path, {}))
        box = PipelineBox()
        box.set_artifact("execute_onboarding.response", onboarding_resp)
        box.set_artifact("generate_semantic_bridge.response", bridge_resp)
        box.set_ref("onboarding_job_id", request.onboarding_job_id)
        box.set_ref("semantic_bridge_job_id", request.semantic_bridge_job_id)
        self.execute(box)
        response = box.get_artifact("generate_knowledge_base.response")
        if not isinstance(response, GenerateKnowledgeBaseJobResponse):
            raise ValueError("Job did not produce a GenerateKnowledgeBaseJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateKnowledgeBaseJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateKnowledgeBaseJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateKnowledgeBaseJobResponse.model_validate(read_json(path, {}))

