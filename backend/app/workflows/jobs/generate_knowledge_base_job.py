from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact
from app.features.generate_knowledge_base.schemas import (
    GenerateKnowledgeBaseJobResponse,
    GenerateKnowledgeBaseRequest,
)
from app.features.knowledge_base.knowledge_base_adapters import (
    OnboardingKnowledgeBaseAdapter,
    SemanticBridgeKnowledgeBaseAdapter,
)
from app.features.knowledge_base.schemas import (
    KnowledgeBaseDocument,
    KnowledgeBaseEvidence,
    KnowledgeBaseManifest,
)
from app.workflows.pipeline import PipelineBox, PipelineJob

GENERIC_TERMS = {
    "criterion", "information", "security", "contract", "contracts", "service",
    "services", "support", "data", "access", "critical", "process", "allow",
    "grant", "provide", "system", "resources", "question", "assessment", "case",
    "framework", "bndes", "needs", "user", "semantic", "contrato", "contratos",
    "contratada", "contratado", "contratante", "servico", "servicos", "prestador",
    "fornecedor", "banco", "obrigacoes", "obrigacao", "disposicoes", "finais",
    "penalidades", "gestao", "execucao", "fornecimento", "manter", "tratar",
    "verificar", "acesso", "dados", "algum", "alguma", "para", "como", "havera",
    "tera", "previsao", "contratual", "prestado", "pretende", "envolva",
}
GENERIC_CLAUSE_TITLE_MARKERS = (
    "vigencia", "pagamento", "equilibrio", "economico", "financeiro",
    "preco", "preÃ§os", "reajuste", "obrigacoes", "disposicoes finais", "penalidades",
)


class GenerateKnowledgeBaseJob(PipelineJob):
    def __init__(self) -> None:
        super().__init__("generate_knowledge_base")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_knowledge_base")
        self.knowledge_bases_dir = ensure_directory(ARTIFACTS_DIR / "knowledge_base")
        self.onboarding_adapter = OnboardingKnowledgeBaseAdapter()
        self.semantic_bridge_adapter = SemanticBridgeKnowledgeBaseAdapter()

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
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        write_json(job_dir / "manifest.json", manifest.model_dump(mode="json"))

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

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_knowledge_base.result.json",
            response.model_dump(mode="json"),
        )
        return box

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: GenerateKnowledgeBaseRequest) -> GenerateKnowledgeBaseJobResponse:
        from app.features.execute_onboarding.schemas import OnboardingJobResponse
        from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse

        onboarding_path = ARTIFACTS_DIR / "execute_onboarding" / request.onboarding_job_id / "job.json"
        bridge_path = ARTIFACTS_DIR / "generate_semantic_bridge" / request.semantic_bridge_job_id / "job.json"
        if not onboarding_path.exists():
            raise ValueError(f"Onboarding job '{request.onboarding_job_id}' not found.")
        if not bridge_path.exists():
            raise ValueError(f"Semantic bridge job '{request.semantic_bridge_job_id}' not found.")
        onboarding_resp = OnboardingJobResponse.model_validate(read_json(onboarding_path, {}))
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
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateKnowledgeBaseJobResponse.model_validate(read_json(path, {}))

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
                term_profile = self._build_term_profile(criterion)
                if not any(term_profile.values()):
                    continue
                candidate_evidences: list[KnowledgeBaseEvidence] = []
                for clause in contract_model.clauses:
                    matched_terms, matched_score, match_profile = self._score_clause_match(
                        clause_title=clause.title,
                        clause_text=clause.text,
                        term_profile=term_profile,
                    )
                    if not matched_terms or matched_score < 2.4:
                        continue
                    link = link_by_clause_id.get(clause.clause_id)
                    candidate_evidences.append(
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
                            matched_score=round(matched_score, 2),
                            match_profile=match_profile,
                        )
                    )
                candidate_evidences.sort(
                    key=lambda item: (item.matched_score, len(item.matched_terms)),
                    reverse=True,
                )
                evidences.extend(candidate_evidences[:3])
        return evidences

    def _build_term_profile(self, criterion) -> dict[str, list[str]]:
        return {
            "concept_terms": self._normalize_terms(criterion.target_concepts),
            "topic_terms": self._normalize_terms(criterion.topic_tags),
            "action_terms": self._normalize_terms(criterion.action_tags),
            "alias_phrases": self._normalize_phrases(criterion.aliases),
        }

    def _score_clause_match(
        self,
        *,
        clause_title: str,
        clause_text: str,
        term_profile: dict[str, list[str]],
    ) -> tuple[list[str], float, str]:
        normalized_title = self._normalize(clause_title)
        normalized_text = self._normalize(f"{clause_title} {clause_text}")
        matched_terms: list[str] = []
        score = 0.0
        strong_hit = False

        for phrase in term_profile["alias_phrases"]:
            if phrase and phrase in normalized_text:
                matched_terms.append(phrase)
                score += 3.0
                strong_hit = True
                if phrase in normalized_title:
                    score += 0.8

        for term in term_profile["concept_terms"]:
            if term and term in normalized_text:
                matched_terms.append(term)
                score += 1.4
                if term in normalized_title:
                    score += 0.5

        for term in term_profile["topic_terms"]:
            if term and term in normalized_text:
                matched_terms.append(term)
                score += 1.1
                if term in normalized_title:
                    score += 0.4

        for term in term_profile["action_terms"]:
            if term and term in normalized_text:
                matched_terms.append(term)
                score += 0.9
                if term in normalized_title:
                    score += 0.3

        generic_title = any(marker in normalized_title for marker in GENERIC_CLAUSE_TITLE_MARKERS)
        if generic_title and not strong_hit and score < 3.0:
            score -= 1.2

        deduped_terms = []
        for term in matched_terms:
            if term not in deduped_terms:
                deduped_terms.append(term)

        if score >= 4.0:
            match_profile = "strong_semantic_match"
        elif score >= 2.4:
            match_profile = "moderate_semantic_match"
        else:
            match_profile = "weak_semantic_match"

        return deduped_terms[:8], score, match_profile

    def _normalize_terms(self, values: list[str]) -> list[str]:
        normalized_terms: list[str] = []
        for value in values:
            for token in value.replace("/", " ").replace("-", " ").split():
                normalized = self._normalize(token).strip()
                if len(normalized) < 4 or normalized in GENERIC_TERMS:
                    continue
                if normalized not in normalized_terms:
                    normalized_terms.append(normalized)
        return normalized_terms

    def _normalize_phrases(self, values: list[str]) -> list[str]:
        normalized_phrases: list[str] = []
        for value in values:
            normalized = " ".join(self._normalize(value).split()).strip()
            if len(normalized) < 6:
                continue
            if normalized not in normalized_phrases:
                normalized_phrases.append(normalized)
        return normalized_phrases

    def _normalize(self, value: str) -> str:
        normalized_value = unicodedata.normalize("NFKD", value)
        ascii_like = "".join(character for character in normalized_value if not unicodedata.combining(character))
        return "".join(character.lower() if character.isalnum() else " " for character in ascii_like)
