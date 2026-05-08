from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.features.analyze_data_sources.schemas import (
    AvailableDataSourceArtifact,
    DataSourceRequirementArtifact,
    GenerateDataSourceAnalysisJobResponse,
    GenerateDataSourceAnalysisRequest,
)
from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.extract_user_intent.service import ExtractUserIntentService
from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_decision_logic.service import GenerateDecisionLogicService
from app.features.multiple_data_sources.service import MultipleDataSourcesService
from app.features.user_information_needs.service import UserInformationNeedsService


class AnalyzeDataSourcesService:
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        multiple_data_sources_service: MultipleDataSourcesService,
        extract_user_intent_service: ExtractUserIntentService,
        generate_decision_logic_service: GenerateDecisionLogicService,
        formal_ontology_service: FormalOntologyService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.user_information_needs_service = user_information_needs_service
        self.multiple_data_sources_service = multiple_data_sources_service
        self.extract_user_intent_service = extract_user_intent_service
        self.generate_decision_logic_service = generate_decision_logic_service
        self.formal_ontology_service = formal_ontology_service
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "analyze_data_sources")

    def start_job(
        self,
        payload: GenerateDataSourceAnalysisRequest,
    ) -> GenerateDataSourceAnalysisJobResponse:
        session = self.user_information_needs_service.get_session(payload.session_id)
        if session is None:
            raise ValueError(f"Session '{payload.session_id}' was not found.")
        source = self.multiple_data_sources_service.get_source(payload.source_id)
        if source is None:
            raise ValueError(f"Source '{payload.source_id}' was not found.")
        user_intent_job = self.extract_user_intent_service.get_job(payload.user_intent_job_id)
        if user_intent_job is None:
            raise ValueError(f"User intent job '{payload.user_intent_job_id}' was not found.")
        decision_logic_job = self.generate_decision_logic_service.get_job(payload.decision_logic_job_id)
        if decision_logic_job is None:
            raise ValueError(
                f"Decision logic job '{payload.decision_logic_job_id}' was not found."
            )

        selected_files = list(source.selected_file_paths)
        file_names = " ".join(Path(path).name.lower() for path in selected_files)
        available_sources = [
            AvailableDataSourceArtifact(
                source_key="uploaded_contract_corpus",
                label="Uploaded contract corpus",
                source_type="contract_corpus",
                path=source.path,
                file_paths=selected_files,
                coverage_tags=["contracts", "clauses", "evidence"],
                rationale="Os contratos enviados sao a fonte primaria do caso e permitem onboarding, KB e grounding.",
            ),
            AvailableDataSourceArtifact(
                source_key="user_need_input",
                label="User need and user informations",
                source_type="user_input",
                coverage_tags=["intent", "questions", "decision_scope"],
                rationale="O texto do usuario ancora o Passo 0 do KOA e define o problema decisorio.",
            ),
        ]
        if session.decision_policies:
            available_sources.append(
                AvailableDataSourceArtifact(
                    source_key="explicit_decision_policies",
                    label="User-supplied decision policies",
                    source_type="decision_policy",
                    coverage_tags=["decision_policies", "thresholds", "resolution_preferences"],
                    rationale="O usuario forneceu decision_policies explicitas para orientar a decisao antes do ranking final.",
                )
            )
        available_sources.append(
            AvailableDataSourceArtifact(
                source_key="domain_policy_profile",
                label="Framework domain policy profile",
                source_type="decision_policy",
                coverage_tags=["thresholds", "conflict_resolution", "equivalence"],
                rationale="O profile padrao do dominio continua disponivel como fallback e como base para commitments posteriores.",
            )
        )
        if payload.base_ontology_id:
            ontology = self.formal_ontology_service.get_base_ontology(payload.base_ontology_id)
            if ontology is not None:
                available_sources.append(
                    AvailableDataSourceArtifact(
                        source_key="domain_ontology",
                        label=ontology.record.name,
                        source_type="formal_ontology",
                        path=ontology.record.path,
                        coverage_tags=["domain_ontology", "formal_vocabulary"],
                        rationale="A ontologia base delimita o vocabulario teorico e os tipos formais aceitos no caso.",
                    )
                )

        required_data_sources: list[DataSourceRequirementArtifact] = [
            DataSourceRequirementArtifact(
                requirement_id="required_contract_corpus",
                label="Corpus contratual principal",
                category="required",
                status="available" if selected_files else "missing",
                coverage_tags=["contracts", "evidence"],
                satisfied_by_source_keys=["uploaded_contract_corpus"] if selected_files else [],
                rationale="Sem os contratos principais o framework nao consegue executar onboarding, KB ou grounding.",
            ),
            DataSourceRequirementArtifact(
                requirement_id="required_user_need",
                label="User need e contexto decisorio",
                category="required",
                status="available",
                coverage_tags=["intent", "decision_scope"],
                satisfied_by_source_keys=["user_need_input"],
                rationale="O KOA exige user_need e user_informations como insumos primarios da decisao.",
            ),
        ]
        if payload.base_ontology_id:
            required_data_sources.append(
                DataSourceRequirementArtifact(
                    requirement_id="required_domain_ontology",
                    label="Ontologia de dominio",
                    category="required",
                    status="available",
                    coverage_tags=["formal_vocabulary"],
                    satisfied_by_source_keys=["domain_ontology"],
                    rationale="O KOA exige domain_ontology para manter os conceitos ancorados em teoria explicita.",
                )
            )

        concept_ids = {
            concept.concept_id for concept in decision_logic_job.concepts
        }
        if "administrative_access" in concept_ids:
            required_data_sources.append(
                self._build_requirement(
                    requirement_id="required_access_scope",
                    label="Descricao tecnica de escopo e acesso",
                    status=(
                        "available"
                        if any(token in file_names for token in ("anexo", "escopo", "referencia", "termo"))
                        else "missing"
                    ),
                    coverage_tags=["administrative_access", "technical_scope"],
                    satisfied_by_source_keys=["uploaded_contract_corpus"]
                    if any(token in file_names for token in ("anexo", "escopo", "referencia", "termo"))
                    else [],
                    rationale="Perguntas sobre acesso administrativo ficam mais fortes quando o caso inclui escopo tecnico ou anexos de acesso.",
                    suggested_examples=["Anexo tecnico", "Termo de referencia", "Escopo de acessos"],
                )
            )
        if "critical_process" in concept_ids:
            required_data_sources.append(
                self._build_requirement(
                    requirement_id="required_criticality_mapping",
                    label="Mapa de processos criticos ou sistemas principais",
                    status=(
                        "available"
                        if any(token in file_names for token in ("critic", "matriz", "inventario", "catalogo"))
                        else "missing"
                    ),
                    coverage_tags=["critical_process", "service_dependency"],
                    satisfied_by_source_keys=["uploaded_contract_corpus"]
                    if any(token in file_names for token in ("critic", "matriz", "inventario", "catalogo"))
                    else [],
                    rationale="Para fechar criticidade ou suporte a sistema principal, o caso fica melhor ancorado quando ha mapeamento explicito de dependencia operacional.",
                    suggested_examples=["Matriz de criticidade", "Catalogo de servicos", "Inventario de sistemas principais"],
                )
            )
        if "sensitive_information" in concept_ids:
            required_data_sources.append(
                self._build_requirement(
                    requirement_id="required_privacy_clauses",
                    label="Clausulas de sigilo, confidencialidade ou LGPD",
                    status="available" if selected_files else "missing",
                    coverage_tags=["sensitive_information", "privacy"],
                    satisfied_by_source_keys=["uploaded_contract_corpus"] if selected_files else [],
                    rationale="O proprio contrato costuma bastar para perguntas de dados pessoais, sigilo e confidencialidade.",
                    suggested_examples=["Clausulas de LGPD", "Clausulas de sigilo", "Anexos de tratamento de dados"],
                )
            )

        complementary_data_sources = [
            DataSourceRequirementArtifact(
                requirement_id="complementary_architecture_docs",
                label="Documentacao complementar de arquitetura ou catalogo de servicos",
                category="complementary",
                status="recommended",
                coverage_tags=["critical_process", "operational_context"],
                rationale="Essas fontes nao sao obrigatorias para rodar o framework, mas ajudam a diferenciar ausencia de evidencia de ausencia real do fato.",
                suggested_examples=["Arquitetura da solucao", "Catalogo de servicos", "Inventario de ativos de TI"],
            ),
            DataSourceRequirementArtifact(
                requirement_id="complementary_access_matrix",
                label="Matriz de acessos, perfis ou privilegios",
                category="complementary",
                status="recommended",
                coverage_tags=["administrative_access", "identity_and_access"],
                rationale="A matriz de acessos fortalece a prova de acesso administrativo ou privilegiado quando o contrato e muito generico.",
                suggested_examples=["Matriz de acessos", "Perfis privilegiados", "Fluxo de VPN ou acesso remoto"],
            ),
            DataSourceRequirementArtifact(
                requirement_id="complementary_supplier_governance",
                label="Documentos de governanca do terceiro ou anexos operacionais",
                category="complementary",
                status="recommended",
                coverage_tags=["subcontracting", "audit_rights"],
                rationale="Esses documentos podem reduzir gaps sobre subcontratacao, auditoria e controles operacionais do fornecedor.",
                suggested_examples=["Plano de governanca", "Anexo operacional", "Checklist de onboarding do fornecedor"],
            ),
        ]

        missing_data_sources = [
            item for item in required_data_sources if item.status == "missing"
        ]

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        data_source_analysis_path = job_dir / "data_source_analysis.json"
        notes = [
            "Este artefato cobre o Passo 2 do KOA: identificacao de required, missing e complementary data sources.",
            "A v3 continua rodando com contratos, mas agora explicita quais fontes faltam para melhorar fechamento decisorio.",
        ]
        write_json(
            data_source_analysis_path,
            {
                "job_id": job_id,
                "session_id": payload.session_id,
                "source_id": payload.source_id,
                "user_intent_job_id": payload.user_intent_job_id,
                "decision_logic_job_id": payload.decision_logic_job_id,
                "base_ontology_id": payload.base_ontology_id,
                "available_data_sources": [
                    item.model_dump(mode="json") for item in available_sources
                ],
                "required_data_sources": [
                    item.model_dump(mode="json") for item in required_data_sources
                ],
                "missing_data_sources": [
                    item.model_dump(mode="json") for item in missing_data_sources
                ],
                "complementary_data_sources": [
                    item.model_dump(mode="json") for item in complementary_data_sources
                ],
                "notes": notes,
            },
        )

        response = GenerateDataSourceAnalysisJobResponse(
            job_id=job_id,
            status="completed",
            session_id=payload.session_id,
            source_id=payload.source_id,
            user_intent_job_id=payload.user_intent_job_id,
            decision_logic_job_id=payload.decision_logic_job_id,
            base_ontology_id=payload.base_ontology_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            data_source_analysis_path=str(data_source_analysis_path),
            available_count=len(available_sources),
            required_count=len(required_data_sources),
            missing_count=len(missing_data_sources),
            complementary_count=len(complementary_data_sources),
            available_data_sources=available_sources,
            required_data_sources=required_data_sources,
            missing_data_sources=missing_data_sources,
            complementary_data_sources=complementary_data_sources,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateDataSourceAnalysisJobResponse | None:
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateDataSourceAnalysisJobResponse.model_validate(payload)

    def _build_requirement(
        self,
        *,
        requirement_id: str,
        label: str,
        status: str,
        coverage_tags: list[str],
        satisfied_by_source_keys: list[str],
        rationale: str,
        suggested_examples: list[str],
    ) -> DataSourceRequirementArtifact:
        return DataSourceRequirementArtifact(
            requirement_id=requirement_id,
            label=label,
            category="required",
            status=status,
            coverage_tags=coverage_tags,
            satisfied_by_source_keys=satisfied_by_source_keys,
            rationale=rationale,
            suggested_examples=suggested_examples,
        )
