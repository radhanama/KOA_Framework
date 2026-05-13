from pathlib import Path
import unicodedata

from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact
from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
from app.features.knowledge_base.knowledge_base_adapters import (
    OnboardingKnowledgeBaseAdapter,
    SemanticBridgeKnowledgeBaseAdapter,
)
from app.features.knowledge_base.schemas import KnowledgeBaseEvidence


class GenerateKnowledgeBaseService:
    # Generic English/Portuguese stopwords — only language structure or KB
    # framework vocabulary. Domain-specific terms (e.g. "contrato", "BNDES")
    # MUST come from the project via ``box.artifacts['generic_terms']``.
    GENERIC_TERMS: frozenset[str] = frozenset({
        # framework vocabulary
        "criterion", "framework", "case", "assessment", "question",
        "needs", "user", "semantic",
        # english structural
        "allow", "grant", "provide", "support",
        # portuguese structural
        "manter", "tratar", "verificar",
        "algum", "alguma", "para", "como", "havera", "tera", "previsao",
        "envolva", "pretende",
    })

    # Clause-title markers default empty — project supplies via Box if
    # ``box.artifacts['clause_title_markers']`` is set.
    GENERIC_CLAUSE_TITLE_MARKERS: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        extra_generic_terms: frozenset[str] | set[str] | None = None,
        clause_title_markers: tuple[str, ...] | None = None,
    ) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_knowledge_base")
        self.knowledge_bases_dir = ensure_directory(ARTIFACTS_DIR / "knowledge_base")
        self.onboarding_adapter = OnboardingKnowledgeBaseAdapter()
        self.semantic_bridge_adapter = SemanticBridgeKnowledgeBaseAdapter()
        # Instance-level overrides built from class defaults + project data.
        base_terms = frozenset(self.GENERIC_TERMS)
        self.generic_terms: frozenset[str] = (
            base_terms | frozenset(extra_generic_terms)
            if extra_generic_terms
            else base_terms
        )
        self.clause_title_markers: tuple[str, ...] = tuple(
            clause_title_markers if clause_title_markers is not None else self.GENERIC_CLAUSE_TITLE_MARKERS
        )

    def get_job(self, job_id: str) -> GenerateKnowledgeBaseJobResponse | None:
        job_file = self.jobs_dir / job_id / "job.json"
        payload = read_json(job_file, default=None)
        if payload is None:
            return None
        return GenerateKnowledgeBaseJobResponse.model_validate(payload)

    def build_evidences(self, onboarding_job, criteria) -> list[KnowledgeBaseEvidence]:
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

        generic_title = any(marker in normalized_title for marker in self.clause_title_markers)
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
                if len(normalized) < 4 or normalized in self.generic_terms:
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


def get_job(job_id: str):
    from datetime import datetime, timezone
    from app.core.artifact_store import get_artifact_store
    from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
    from app.features.knowledge_base.schemas import KnowledgeBaseManifest

    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateKnowledgeBaseJobResponse.model_validate(data)
    # KB artifact lives at artifacts/knowledge_base/<job_id>/knowledge_base.json
    kb_file = ARTIFACTS_DIR / "knowledge_base" / job_id / "knowledge_base.json"
    payload = read_json(kb_file, default=None)
    if payload is None:
        return None
    manifest_data = payload.get("manifest", {})
    return GenerateKnowledgeBaseJobResponse(
        job_id=manifest_data.get("knowledge_base_id", job_id),
        status="completed",
        onboarding_job_id=manifest_data.get("onboarding_job_id", ""),
        semantic_bridge_job_id=manifest_data.get("semantic_bridge_job_id", ""),
        semantic_requirements_job_id=manifest_data.get("semantic_requirements_job_id", ""),
        created_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        artifact_directory=str(kb_file.parent),
        knowledge_base_id=manifest_data.get("knowledge_base_id", job_id),
        knowledge_base_path=str(kb_file),
        contract_count=len(payload.get("contracts", [])),
        criterion_count=len(payload.get("criteria", [])),
        evidence_count=len(payload.get("evidences", [])),
        manifest=KnowledgeBaseManifest.model_validate(manifest_data),
        contracts=payload.get("contracts", []),
        criteria=payload.get("criteria", []),
        evidences=payload.get("evidences", []),
        notes=payload.get("notes", []),
    )
