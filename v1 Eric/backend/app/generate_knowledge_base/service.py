from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.execute_onboarding.source_linking.schemas import SourceLinksArtifact
from app.execute_onboarding.service import ExecuteOnboardingService
from app.generate_knowledge_base.schemas import (
    GenerateKnowledgeBaseJobResponse,
    GenerateKnowledgeBaseRequest,
)
from app.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.knowledge_base.knowledge_base_adapters import (
    OnboardingKnowledgeBaseAdapter,
    SemanticBridgeKnowledgeBaseAdapter,
)
from app.knowledge_base.schemas import (
    KnowledgeBaseDocument,
    KnowledgeBaseEvidence,
    KnowledgeBaseManifest,
)


class GenerateKnowledgeBaseService:
    def __init__(
        self,
        execute_onboarding_service: ExecuteOnboardingService,
        generate_semantic_bridge_service: GenerateSemanticBridgeService,
    ) -> None:
        self.execute_onboarding_service = execute_onboarding_service
        self.generate_semantic_bridge_service = generate_semantic_bridge_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_knowledge_base")
        self.knowledge_bases_dir = ensure_directory(ARTIFACTS_DIR / "knowledge_base")
        self.onboarding_adapter = OnboardingKnowledgeBaseAdapter()
        self.semantic_bridge_adapter = SemanticBridgeKnowledgeBaseAdapter()

    def start_job(self, payload: GenerateKnowledgeBaseRequest) -> GenerateKnowledgeBaseJobResponse:
        onboarding_job = self.execute_onboarding_service.get_job(payload.onboarding_job_id)
        if onboarding_job is None:
            raise ValueError(f"Onboarding job '{payload.onboarding_job_id}' was not found.")

        semantic_bridge_job = self.generate_semantic_bridge_service.get_job(payload.semantic_bridge_job_id)
        if semantic_bridge_job is None:
            raise ValueError(
                f"Semantic bridge job '{payload.semantic_bridge_job_id}' was not found."
            )

        contracts = self.onboarding_adapter.load_contracts(onboarding_job)
        criteria = self.semantic_bridge_adapter.load_criteria(semantic_bridge_job)
        evidences = self._build_evidences(onboarding_job=onboarding_job, criteria=criteria)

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
            "Phase 4 knowledge base keeps contracts, criteria and evidence links in a simple persisted JSON document.",
            "Evidence matching is heuristic and based on semantic bridge tags, aliases and target concepts.",
        ]
        manifest = KnowledgeBaseManifest(
            knowledge_base_id=knowledge_base_id,
            created_at=created_at,
            onboarding_job_id=payload.onboarding_job_id,
            semantic_bridge_job_id=payload.semantic_bridge_job_id,
            semantic_requirements_job_id=semantic_bridge_job.semantic_requirements_job_id,
            contract_count=len(contracts),
            criterion_count=len(criteria),
            evidence_count=len(evidences),
            adapter_ids=[
                self.onboarding_adapter.adapter_id,
                self.semantic_bridge_adapter.adapter_id,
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
            onboarding_job_id=payload.onboarding_job_id,
            semantic_bridge_job_id=payload.semantic_bridge_job_id,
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
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        write_json(job_dir / "manifest.json", manifest.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateKnowledgeBaseJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        payload = read_json(job_file, default=None)
        if payload is None:
            return None
        return GenerateKnowledgeBaseJobResponse.model_validate(payload)

    def _build_evidences(self, onboarding_job, criteria) -> list[KnowledgeBaseEvidence]:
        evidences: list[KnowledgeBaseEvidence] = []
        for contract in onboarding_job.contracts:
            contract_model = ContractModelArtifact.model_validate(
                read_json(Path(contract.contract_model_path), default={})
            )
            source_links = SourceLinksArtifact.model_validate(
                read_json(Path(contract.source_links_path), default={})
            )
            link_by_clause_id = {link.clause_id: link for link in source_links.links}

            for criterion in criteria:
                matched_count = 0
                terms = self._extract_terms(criterion)
                if not terms:
                    continue
                for clause in contract_model.clauses:
                    matched_terms = self._find_matched_terms(clause.text, terms)
                    if not matched_terms:
                        continue
                    link = link_by_clause_id.get(clause.clause_id)
                    evidences.append(
                        KnowledgeBaseEvidence(
                            evidence_id=f"{criterion.criterion_id}:{contract_model.contract_id}:{clause.clause_id}",
                            criterion_id=criterion.criterion_id,
                            contract_id=contract_model.contract_id,
                            clause_id=clause.clause_id,
                            clause_title=clause.title,
                            source_path=link.source_path if link else contract_model.source_path,
                            source_name=link.source_name if link else contract_model.source_name,
                            evidence_excerpt=(
                                link.evidence_excerpt if link else clause.evidence_excerpt
                            ),
                            matched_terms=matched_terms,
                        )
                    )
                    matched_count += 1
                    if matched_count >= 3:
                        break
        return evidences

    def _extract_terms(self, criterion) -> list[str]:
        candidates = (
            criterion.target_concepts
            + criterion.topic_tags
            + criterion.action_tags
            + criterion.aliases
            + [criterion.label, criterion.intent]
        )
        terms: list[str] = []
        for candidate in candidates:
            for raw_term in candidate.replace("/", " ").replace("-", " ").split():
                normalized = self._normalize(raw_term)
                if len(normalized) < 4:
                    continue
                if normalized not in terms:
                    terms.append(normalized)
        return terms

    def _find_matched_terms(self, text: str, terms: list[str]) -> list[str]:
        normalized_text = self._normalize(text)
        return [term for term in terms if term in normalized_text][:5]

    def _normalize(self, value: str) -> str:
        return "".join(character.lower() if character.isalnum() else " " for character in value)
