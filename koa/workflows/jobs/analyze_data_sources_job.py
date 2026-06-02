from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.analyze_data_sources.schemas import (
    AvailableDataSourceArtifact,
    DataSourceRequirementArtifact,
    GenerateDataSourceAnalysisJobResponse,
    GenerateDataSourceAnalysisRequest,
)
from koa.features.analyze_data_sources import service as analyze_data_sources_service
from koa.features.extract_user_intent import service as extract_user_intent_service
from koa.features.extract_user_intent.schemas import GenerateUserIntentJobResponse
from koa.features.generate_decision_logic import service as generate_decision_logic_service
from koa.features.generate_decision_logic.schemas import GenerateDecisionLogicJobResponse
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class AnalyzeDataSourcesJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="analyze_data_sources",
        label="Data source analysis",
        summary="Required, missing, and complementary sources identified before grounding.",
        role="primary",
    )

    def __init__(self) -> None:
        super().__init__("analyze_data_sources")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "analyze_data_sources")

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("user_intent_job_id")
            and box.get_ref("decision_logic_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        from koa.factories import (
            get_user_information_needs_service,
            get_multiple_data_sources_service,
            get_formal_ontology_service,
        )

        session_id = box.session_id or ""
        source_id = box.source_id or ""
        base_ontology_id = box.bootstrap_options.base_ontology_id or None

        session = get_user_information_needs_service().get_session(session_id)
        if session is None:
            raise ValueError(f"Session '{session_id}' was not found.")

        source = get_multiple_data_sources_service().get_source(source_id)
        if source is None:
            raise ValueError(f"Source '{source_id}' was not found.")

        user_intent_job = box.get_artifact("extract_user_intent.response")
        if user_intent_job is None:
            raise ValueError("extract_user_intent.response not found in box.")

        decision_logic_job = box.get_artifact("generate_decision_logic.response")
        if decision_logic_job is None:
            raise ValueError("generate_decision_logic.response not found in box.")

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
        if base_ontology_id:
            ontology = get_formal_ontology_service().get_base_ontology(base_ontology_id)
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
                label="Corpus principal do caso",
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
        if base_ontology_id:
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

        concept_ids = {concept.concept_id for concept in decision_logic_job.concepts}
        if "administrative_access" in concept_ids:
            required_data_sources.append(
                analyze_data_sources_service.build_requirement(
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
                analyze_data_sources_service.build_requirement(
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
                analyze_data_sources_service.build_requirement(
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

        missing_data_sources = [item for item in required_data_sources if item.status == "missing"]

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
                "session_id": session_id,
                "source_id": source_id,
                "user_intent_job_id": str(box.get_ref("user_intent_job_id", "")),
                "decision_logic_job_id": str(box.get_ref("decision_logic_job_id", "")),
                "base_ontology_id": base_ontology_id,
                "available_data_sources": [item.model_dump(mode="json") for item in available_sources],
                "required_data_sources": [item.model_dump(mode="json") for item in required_data_sources],
                "missing_data_sources": [item.model_dump(mode="json") for item in missing_data_sources],
                "complementary_data_sources": [item.model_dump(mode="json") for item in complementary_data_sources],
                "notes": notes,
            },
        )

        response = GenerateDataSourceAnalysisJobResponse(
            job_id=job_id,
            status="completed",
            session_id=session_id,
            source_id=source_id,
            user_intent_job_id=str(box.get_ref("user_intent_job_id", "")),
            decision_logic_job_id=str(box.get_ref("decision_logic_job_id", "")),
            base_ontology_id=base_ontology_id,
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
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="data_source_analysis_job_id",
        )
        box.set_artifact("analyze_data_sources.response", response)
        box.set_artifact("analyze_data_sources.job_id", response.job_id)
        return box

    def start_job(self, request: GenerateDataSourceAnalysisRequest) -> GenerateDataSourceAnalysisJobResponse:
        store = get_artifact_store()

        data = store.load_by_job_id(request.user_intent_job_id)
        if data is not None:
            intent_resp = GenerateUserIntentJobResponse.model_validate(data)
        else:
            intent_resp = extract_user_intent_service.get_job(request.user_intent_job_id)
            if intent_resp is None:
                raise ValueError(f"User intent job '{request.user_intent_job_id}' was not found.")

        data = store.load_by_job_id(request.decision_logic_job_id)
        if data is not None:
            logic_resp = GenerateDecisionLogicJobResponse.model_validate(data)
        else:
            logic_resp = generate_decision_logic_service.get_job(request.decision_logic_job_id)
            if logic_resp is None:
                raise ValueError(f"Decision logic job '{request.decision_logic_job_id}' was not found.")

        box = PipelineBox()
        box.session_id = request.session_id
        box.source_id = request.source_id
        if request.base_ontology_id:
            box.bootstrap_options.base_ontology_id = request.base_ontology_id
        box.set_artifact("extract_user_intent.response", intent_resp)
        box.set_ref("user_intent_job_id", request.user_intent_job_id)
        box.set_artifact("generate_decision_logic.response", logic_resp)
        box.set_ref("decision_logic_job_id", request.decision_logic_job_id)

        self.execute(box)
        response = box.get_artifact("analyze_data_sources.response")
        if not isinstance(response, GenerateDataSourceAnalysisJobResponse):
            raise ValueError("Job did not produce a GenerateDataSourceAnalysisJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateDataSourceAnalysisJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateDataSourceAnalysisJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateDataSourceAnalysisJobResponse.model_validate(read_json(path, {}))
