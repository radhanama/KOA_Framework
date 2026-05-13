from datetime import datetime, timezone
from pathlib import Path

from app.features.execute_onboarding.schemas import OnboardedContractArtifact, OnboardingJobResponse
from app.features.extract_semantic_requirements.schemas import (
    SemanticNeedAmbiguity,
    SemanticNeedCondition,
    SemanticNeedEntity,
    SemanticNeedRelation,
    SemanticRequirementConcept,
    SemanticRequirementQuestion,
    SemanticRequirementsJobResponse,
)
from app.features.generate_answers.schemas import (
    AnswerEvidenceArtifact,
    GenerateAnswersJobResponse,
    GeneratedAnswerArtifact,
)
from app.features.generate_competency_questions.schemas import (
    CompetencyQuestionArtifact,
    GenerateCompetencyQuestionsJobResponse,
)
from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
from app.features.generate_ontology_bootstrap.schemas import (
    GenerateOntologyBootstrapJobResponse,
    GoldContractCandidate,
    OntologyBootstrapSummary,
)
from app.features.generate_semantic_ground.schemas import (
    GenerateSemanticGroundJobResponse,
    SemanticGroundConditionAssessment,
    SemanticGroundLink,
)
from app.features.generate_ufo_projection.schemas import (
    GenerateUfoProjectionJobResponse,
    UfoProjectionEntity,
    UfoProjectionRelation,
)
from app.features.generate_semantic_bridge.schemas import (
    SemanticBridgeCondition,
    SemanticBridgeCriterion,
    SemanticBridgeJobResponse,
    SemanticBridgeMapping,
    SemanticBridgeSignature,
)
from app.features.knowledge_base.schemas import (
    KnowledgeBaseContract,
    KnowledgeBaseCriterion,
    KnowledgeBaseEvidence,
    KnowledgeBaseManifest,
)
from app.features.user_information_needs.schemas import SessionCreateRequest
from app.workflows.jobs import (
    ExecuteOnboardingJob,
    ExtractSemanticRequirementsJob,
    GenerateAnswersJob,
    GenerateCompetencyQuestionsJob,
    GenerateKnowledgeBaseJob,
    GenerateOntologyBootstrapJob,
    GenerateSemanticGroundJob,
    GenerateSemanticBridgeJob,
    GenerateUfoProjectionJob,
)
from app.workflows.orchestration import EricLeaoPipelineFactory
from app.workflows.pipeline import PipelineBox, PipelineJob
from project.api.dependencies import (
    get_answer_enhancer_service,
    get_domain_policy_service,
    get_formal_ontology_service,
    get_multiple_data_sources_service,
    get_source_registry,
    get_user_information_needs_service,
)


class AppendArtifactJob(PipelineJob):
    def __init__(self) -> None:
        super().__init__("append_artifact")

    def validate(self, box: PipelineBox) -> bool:
        return True

    def execute(self, box: PipelineBox) -> PipelineBox:
        box.set_artifact("status", "ok")
        box.metadata["executed"] = True
        return box


class SkippedJob(PipelineJob):
    def __init__(self) -> None:
        super().__init__("skipped_job")

    def validate(self, box: PipelineBox) -> bool:
        return False

    def execute(self, box: PipelineBox) -> PipelineBox:
        raise AssertionError("Skipped jobs must not execute.")


class _FakeRegistry:
    def get(self, source_id: str):
        class _Source:
            selected_file_paths = ["C:/contracts/doc1.txt"]

        return _Source() if source_id == "source-1" else None


class _FakeSourceService:
    def __init__(self) -> None:
        self.registry = _FakeRegistry()


class FakeExecuteOnboardingService:
    def __init__(self) -> None:
        self.source_service = _FakeSourceService()
        self.last_payload = None
        self.payloads = []

    def start_job(self, payload):
        self.last_payload = payload
        self.payloads.append(payload)
        suffix = "governed" if payload.governed_mode else "structural"
        job_id = f"job-{suffix}-{len(self.payloads)}"
        return OnboardingJobResponse(
            job_id=job_id,
            status="completed",
            source_id=payload.source_id,
            source_name="Test Source",
            file_count=len(payload.file_paths or ["C:/contracts/doc1.txt"]),
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory=f"C:/artifacts/execute_onboarding/{job_id}",
            contracts=[
                OnboardedContractArtifact(
                    contract_id="contract-1",
                    source_path="C:/contracts/doc1.txt",
                    file_type="txt",
                    text_length=120,
                    clause_count=4,
                    contract_model_path=f"C:/artifacts/execute_onboarding/{job_id}/contracts/contract-1.json",
                    contract_prolog_path=f"C:/artifacts/execute_onboarding/{job_id}/contracts_prolog/contract-1.pl",
                    source_links_path=f"C:/artifacts/execute_onboarding/{job_id}/source_links/contract-1.json",
                    trust_report_path=f"C:/artifacts/execute_onboarding/{job_id}/trust_reports/contract-1.json",
                )
            ],
            message="Onboarding completed successfully.",
            governed_mode=payload.governed_mode,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
        )


class FakeGenerateOntologyBootstrapService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return GenerateOntologyBootstrapJobResponse(
            job_id="bootstrap-123",
            status="completed",
            onboarding_job_id=payload.onboarding_job_id,
            base_ontology_id=payload.base_ontology_id,
            selected_gold_contract_ids=["contract-1"],
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_ontology_bootstrap/bootstrap-123",
            ontology_bootstrap_path="C:/artifacts/generate_ontology_bootstrap/bootstrap-123/ontology_bootstrap.json",
            ontology_bootstrap_prolog_path="C:/artifacts/generate_ontology_bootstrap/bootstrap-123/ontology_bootstrap.pl",
            selection_report_path="C:/artifacts/generate_ontology_bootstrap/bootstrap-123/bootstrap_selection_report.json",
            selection_strategy=payload.selection_strategy,
            base_ontology_name="UFO Service Contract v2",
            candidates=[
                GoldContractCandidate(
                    contract_id="contract-1",
                    score=15.2,
                    reasons=["4 clauses extracted", "3 metadata keys found"],
                )
            ],
            frozen_tbox_predicates=["allowed_metadata_key/1", "allowed_fact_type/1"],
            ontology_bootstrap_payload={"selected_gold_contract_ids": ["contract-1"]},
            ontology_bootstrap_prolog_content="selected_gold_contract('contract-1').",
            summary=OntologyBootstrapSummary(
                bootstrap_id="bootstrap-123",
                base_ontology_id=payload.base_ontology_id,
                selected_gold_contract_ids=["contract-1"],
                allowed_metadata_keys=["contract_number"],
                allowed_fact_types=["service_level"],
                canonical_entity_labels=["contract"],
                canonical_relation_types=["has_clause"],
                canonical_condition_predicates=["requires_confidentiality_evidence"],
            ),
            notes=["Bootstrap completed successfully."],
        )


class FakeExtractSemanticRequirementsService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return SemanticRequirementsJobResponse(
            job_id="requirements-123",
            status="completed",
            session_id=payload.session_id,
            onboarding_job_id=payload.onboarding_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/extract_semantic_requirements/requirements-123",
            semantic_requirements_path="C:/artifacts/extract_semantic_requirements/requirements-123/semantic_requirements.json",
            concept_count=1,
            question_count=1,
            concepts=[
                SemanticRequirementConcept(
                    concept_id="concept-1",
                    label="critical contract",
                    description="Critical contract concept",
                    source="session",
                )
            ],
            entities=[
                SemanticNeedEntity(
                    entity_id="entity-1",
                    label="contract",
                    entity_type="document",
                    source="session",
                )
            ],
            relations=[
                SemanticNeedRelation(
                    relation_id="relation-1",
                    relation_type="depends_on",
                    source_entity_id="entity-1",
                    target_entity_id="entity-1",
                    source="heuristic",
                )
            ],
            conditions=[
                SemanticNeedCondition(
                    condition_id="condition-1",
                    label="must protect data",
                    condition_kind="obligation",
                    predicate="protects_data",
                    expected_value="true",
                    source="heuristic",
                    truth_requirement="explicit_or_implied",
                    evidence_requirement="clause",
                )
            ],
            ambiguities=[
                SemanticNeedAmbiguity(
                    ambiguity_id="ambiguity-1",
                    category="scope",
                    question="Which contract scope matters most?",
                    why_ambiguous="Multiple clauses match.",
                )
            ],
            question_frames=[
                SemanticRequirementQuestion(
                    question_id="question-1",
                    question="Which contracts are critical?",
                    intent="identify_critical_contracts",
                    source="session",
                    target_entity_ids=["entity-1"],
                    target_condition_ids=["condition-1"],
                )
            ],
            generic_notes=["Requirements extracted."],
            bndes_specific_notes=["BNDES heuristics applied."],
            heuristic_notes=["Heuristic extraction."],
        )


class FakeGenerateSemanticBridgeService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return SemanticBridgeJobResponse(
            job_id="bridge-123",
            status="completed",
            semantic_requirements_job_id=payload.semantic_requirements_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_semantic_bridge/bridge-123",
            semantic_bridge_path="C:/artifacts/generate_semantic_bridge/bridge-123/semantic_bridge.json",
            criterion_count=1,
            signature_count=1,
            criteria=[
                SemanticBridgeCriterion(
                    criterion_id="criterion-1",
                    label="Criticality criterion",
                    question_id="question-1",
                    intent="identify_critical_contracts",
                    target_concepts=["critical contract"],
                    target_entity_ids=["entity-1"],
                    required_condition_ids=["condition-1"],
                )
            ],
            signatures=[
                SemanticBridgeSignature(
                    criterion_id="criterion-1",
                    topic_tags=["criticality"],
                    action_tags=["identify"],
                    aliases=["critical contract"],
                    normalized_concepts=["critical_contract"],
                )
            ],
            mappings=[
                SemanticBridgeMapping(
                    mapping_id="mapping-1",
                    question_id="question-1",
                    source_fragment="critical contracts",
                    mapped_entity_ids=["entity-1"],
                    mapped_condition_ids=["condition-1"],
                    rationale="Direct match.",
                )
            ],
            conditions=[
                SemanticBridgeCondition(
                    condition_id="condition-1",
                    criterion_id="criterion-1",
                    label="Must protect data",
                    predicate="protects_data",
                    expected_value="true",
                    evaluation_rule="all_required",
                    evidence_terms=["data", "protect"],
                )
            ],
            generic_notes=["Bridge generated."],
            bndes_specific_notes=["BNDES bridge heuristics applied."],
            heuristic_notes=["Heuristic bridge generation."],
        )


class FakeGenerateKnowledgeBaseService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        manifest = KnowledgeBaseManifest(
            knowledge_base_id="kb-123",
            created_at=datetime.now(timezone.utc),
            onboarding_job_id=payload.onboarding_job_id,
            semantic_bridge_job_id=payload.semantic_bridge_job_id,
            semantic_requirements_job_id="requirements-123",
            contract_count=1,
            criterion_count=1,
            evidence_count=1,
            adapter_ids=["onboarding_contracts", "semantic_bridge_criteria"],
            artifact_directory="C:/artifacts/knowledge_base/kb-123",
            knowledge_base_path="C:/artifacts/knowledge_base/kb-123/knowledge_base.json",
        )
        return GenerateKnowledgeBaseJobResponse(
            job_id="kb-job-123",
            status="completed",
            onboarding_job_id=payload.onboarding_job_id,
            semantic_bridge_job_id=payload.semantic_bridge_job_id,
            semantic_requirements_job_id="requirements-123",
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_knowledge_base/kb-job-123",
            knowledge_base_id="kb-123",
            knowledge_base_path="C:/artifacts/knowledge_base/kb-123/knowledge_base.json",
            contract_count=1,
            criterion_count=1,
            evidence_count=1,
            manifest=manifest,
            contracts=[
                KnowledgeBaseContract(
                    contract_id="contract-1",
                    source_path="C:/contracts/doc1.txt",
                    source_name="doc1.txt",
                    file_type="txt",
                    clause_count=4,
                    text_length=120,
                    matched_criteria=["criterion-1"],
                )
            ],
            criteria=[
                KnowledgeBaseCriterion(
                    criterion_id="criterion-1",
                    label="Criticality criterion",
                    question_id="question-1",
                    intent="identify_critical_contracts",
                    target_concepts=["critical contract"],
                    target_entity_ids=["entity-1"],
                    required_condition_ids=["condition-1"],
                    topic_tags=["criticality"],
                    action_tags=["identify"],
                    aliases=["critical contract"],
                    evidence_count=1,
                    contract_ids=["contract-1"],
                )
            ],
            evidences=[
                KnowledgeBaseEvidence(
                    evidence_id="evidence-1",
                    criterion_id="criterion-1",
                    contract_id="contract-1",
                    clause_id="clause-1",
                    clause_title="Security clause",
                    source_path="C:/contracts/doc1.txt",
                    source_name="doc1.txt",
                    evidence_excerpt="The contractor must protect data.",
                    matched_terms=["protect", "data"],
                )
            ],
            notes=["Knowledge base generated."],
        )


class FakeGenerateCompetencyQuestionsService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return GenerateCompetencyQuestionsJobResponse(
            job_id="cq-123",
            status="completed",
            knowledge_base_id=payload.knowledge_base_id,
            onboarding_job_id="job-governed-2",
            semantic_requirements_job_id="requirements-123",
            semantic_bridge_job_id="bridge-123",
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_competency_questions/cq-123",
            competency_questions_path="C:/artifacts/generate_competency_questions/cq-123/competency_questions.json",
            question_count=1,
            questions=[
                CompetencyQuestionArtifact(
                    question_id="cq_criterion-1",
                    question="Which contracts are critical?",
                    intent="identify_critical_contracts",
                    criterion_id="criterion-1",
                    source_question_id="question-1",
                    target_concepts=["critical contract"],
                    target_entity_ids=["entity-1"],
                    required_condition_ids=["condition-1"],
                    contracts_covered=["contract-1"],
                    evidence_count=1,
                    source_artifacts=["knowledge_base", "extract_semantic_requirements"],
                )
            ],
            generic_notes=["Competency questions generated."],
            bndes_specific_notes=["BNDES wording preserved."],
            heuristic_notes=["Heuristic generation."],
        )


class FakeGenerateSemanticGroundService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return GenerateSemanticGroundJobResponse(
            job_id="ground-123",
            status="completed",
            session_id=payload.session_id,
            semantic_requirements_job_id=payload.semantic_requirements_job_id,
            semantic_bridge_job_id=payload.semantic_bridge_job_id,
            knowledge_base_id=payload.knowledge_base_id,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            ufo_projection_job_id=payload.ufo_projection_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_semantic_ground/ground-123",
            semantic_ground_path="C:/artifacts/generate_semantic_ground/ground-123/semantic_ground.json",
            semantic_ground_prolog_path="C:/artifacts/generate_semantic_ground/ground-123/semantic_ground.pl",
            semantic_ground_report_path="C:/artifacts/generate_semantic_ground/ground-123/semantic_ground_report.json",
            link_count=1,
            links=[
                SemanticGroundLink(
                    link_id="ground:criterion-1",
                    criterion_id="criterion-1",
                    question_id="question-1",
                    concept_ids=["critical contract"],
                    evidence_ids=["evidence-1"],
                    support_type="formal_evaluable_grounding",
                    satisfied_condition_ids=["condition-1"],
                    grounding_verdict="grounded",
                    closure_status="closed",
                )
            ],
            condition_assessments=[
                SemanticGroundConditionAssessment(
                    condition_id="condition-1",
                    criterion_id="criterion-1",
                    predicate="protects_data",
                    expected_value="true",
                    status="satisfied",
                    explanation="Condition satisfied by evidence.",
                )
            ],
            gaps=[],
            ambiguities=[],
            policy_snapshot=None,
            closure_status="closed",
            semantic_ground_report={"closure_status": "closed"},
            semantic_ground_prolog_content="grounded('criterion-1').",
            notes=["Semantic ground generated."],
        )


class FakeGenerateAnswersService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return GenerateAnswersJobResponse(
            job_id="answers-123",
            status="completed",
            knowledge_base_id=payload.knowledge_base_id,
            competency_questions_job_id=payload.competency_questions_job_id,
            session_id=payload.session_id,
            onboarding_job_id="job-governed-2",
            semantic_requirements_job_id="requirements-123",
            semantic_bridge_job_id="bridge-123",
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            ufo_projection_job_id=payload.ufo_projection_job_id,
            semantic_ground_job_id=payload.semantic_ground_job_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_answers/answers-123",
            answers_path="C:/artifacts/generate_answers/answers-123/answers.json",
            answer_count=1,
            llm_enhancement_requested=payload.use_llm_enhancer,
            llm_enhancement_available=False,
            llm_enhancement_applied=False,
            enhancement_style=payload.enhancement_style,
            answers=[
                GeneratedAnswerArtifact(
                    answer_id="answer-1",
                    question_id="cq_criterion-1",
                    question="Which contracts are critical?",
                    criterion_id="criterion-1",
                    answer_status="supported",
                    user_need_alignment="direct",
                    answer_summary="Contract 1 is critical.",
                    rationale="Grounded evidence supports criticality.",
                    contracts_considered=["contract-1"],
                    artifacts_used=["knowledge_base", "generate_competency_questions"],
                    formal_artifacts_used=["generate_semantic_ground"],
                    formal_grounding_links=["ground:criterion-1"],
                    evidences=[
                        AnswerEvidenceArtifact(
                            evidence_id="evidence-1",
                            contract_id="contract-1",
                            clause_id="clause-1",
                            clause_title="Security clause",
                            source_path="C:/contracts/doc1.txt",
                            source_name="doc1.txt",
                            evidence_excerpt="The contractor must protect data.",
                        )
                    ],
                )
            ],
            generic_notes=["Answers generated."],
            bndes_specific_notes=["BNDES answer heuristics applied."],
            heuristic_notes=["Heuristic answer ranking."],
            llm_notes=[],
        )


class FakeGenerateUfoProjectionService:
    def __init__(self) -> None:
        self.last_payload = None

    def start_job(self, payload):
        self.last_payload = payload
        return GenerateUfoProjectionJobResponse(
            job_id="ufo-123",
            status="completed",
            onboarding_job_id=payload.onboarding_job_id,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            base_ontology_id=payload.base_ontology_id,
            created_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
            artifact_directory="C:/artifacts/generate_ufo_projection/ufo-123",
            ufo_projection_path="C:/artifacts/generate_ufo_projection/ufo-123/ufo_projection.json",
            ufo_projection_prolog_path="C:/artifacts/generate_ufo_projection/ufo-123/ufo_projection.pl",
            mapping_report_path="C:/artifacts/generate_ufo_projection/ufo-123/ufo_mapping_report.json",
            entity_count=2,
            entities=[
                UfoProjectionEntity(
                    entity_id="contract-1:contract_relator",
                    entity_type="legal_relator",
                    source_contract_id="contract-1",
                ),
                UfoProjectionEntity(
                    entity_id="contract-1:bndes_agent",
                    entity_type="agent",
                    source_contract_id="contract-1",
                ),
            ],
            relations=[
                UfoProjectionRelation(
                    relation_id="contract-1:participates_in:a:b",
                    relation_type="participates_in",
                    source_entity_id="contract-1:bndes_agent",
                    target_entity_id="contract-1:contract_relator",
                    source_contract_id="contract-1",
                )
            ],
            mapping_report={"entity_count": 2, "relation_count": 1},
            ufo_projection_prolog_content="ufo_entity('contract-1:contract_relator','legal_relator','contract-1').",
            notes=["UFO projection generated."],
        )


def test_v2_pipeline_runner_persists_run_metadata() -> None:
    runner = EricLeaoPipelineFactory.create_runner(
        name="test_pipeline",
        jobs=[AppendArtifactJob(), SkippedJob()],
    )

    box, result = runner.run(PipelineBox(session_id="session-1"))

    assert box.get_artifact("status") == "ok"
    assert box.metadata["executed"] is True
    assert result.pipeline_name == "test_pipeline"
    assert result.run_id == box.run_id
    assert result.skipped_jobs == ["skipped_job"]
    assert box.require_run_directory().joinpath("pipeline_run.json").exists()


def _prepare_source_and_session(tmp_path: Path) -> tuple[str, str, str]:
    source_dir = tmp_path / "contracts"
    source_dir.mkdir(parents=True, exist_ok=True)
    source_file = source_dir / "doc1.txt"
    source_file.write_text(
        "CONTRATO DE SERVICOS\n\n"
        "Clausula 1 - Objeto: manutencao de sistemas.\n"
        "Clausula 2 - Seguranca: proteger dados sensiveis.\n"
        "Clausula 3 - SLA: atendimento em ate 4 horas.\n",
        encoding="utf-8",
    )

    session = get_user_information_needs_service().create_session(
        SessionCreateRequest(
            provider="gemini",
            api_key="",
            llm_model="gemini-2.0-flash",
            user_information_needs="Quero identificar criterios de seguranca e especialistas.",
            decision_policies="Priorizar evidencias textuais explicitas.",
            case_name="unit-test",
        )
    )

    registry = get_source_registry()
    source = registry.upsert(name=f"test-source-{session.session_id}", path=str(source_dir))
    registry.select(source.source_id, [str(source_file)])
    return source.source_id, str(source_file), session.session_id


def _build_execute_job(*, governed_mode: bool | None = None, job_name: str = "execute_onboarding", artifact_prefix: str = "execute_onboarding") -> ExecuteOnboardingJob:
    return ExecuteOnboardingJob(
        source_service=get_multiple_data_sources_service(),
        user_information_needs_service=get_user_information_needs_service(),
        answer_enhancer_service=get_answer_enhancer_service(),
        governed_mode=governed_mode,
        job_name=job_name,
        artifact_prefix=artifact_prefix,
    )


def _build_bootstrap_job() -> GenerateOntologyBootstrapJob:
    return GenerateOntologyBootstrapJob(formal_ontology_service=get_formal_ontology_service())


def _build_ufo_job() -> GenerateUfoProjectionJob:
    return GenerateUfoProjectionJob(formal_ontology_service=get_formal_ontology_service())


def _build_extract_job() -> ExtractSemanticRequirementsJob:
    return ExtractSemanticRequirementsJob(
        user_information_needs_service=get_user_information_needs_service(),
        formal_ontology_service=get_formal_ontology_service(),
    )


def _build_ground_job() -> GenerateSemanticGroundJob:
    return GenerateSemanticGroundJob(
        user_information_needs_service=get_user_information_needs_service(),
        domain_policy_service=get_domain_policy_service(),
    )


def test_execute_onboarding_job_reuses_v1_service_and_persists_result(tmp_path: Path) -> None:
    source_id, file_path, session_id = _prepare_source_and_session(tmp_path)
    box = EricLeaoPipelineFactory.create_onboarding_box(
        source_id=source_id,
        file_paths=[file_path],
        session_id=session_id,
        governed_mode=True,
        ontology_bootstrap_job_id="bootstrap-1",
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="execute_onboarding",
        jobs=[_build_execute_job()],
    )

    final_box, result = runner.run(box)
    response = final_box.get_artifact("execute_onboarding.response")

    assert isinstance(response, OnboardingJobResponse)
    assert response.governed_mode is True
    assert final_box.metadata["onboarding_job_id"] == response.job_id
    assert final_box.upstream_jobs["execute_onboarding"] == response.job_id
    assert final_box.get_artifact("execute_onboarding.job_id") == response.job_id
    assert result.pipeline_name == "execute_onboarding"
    assert final_box.require_run_directory().joinpath("execute_onboarding.result.json").exists()


def test_onboarding_and_bootstrap_jobs_share_state_through_box(tmp_path: Path) -> None:
    source_id, file_path, session_id = _prepare_source_and_session(tmp_path)
    box = EricLeaoPipelineFactory.create_onboarding_bootstrap_box(
        source_id=source_id,
        file_paths=[file_path],
        session_id=session_id,
        base_ontology_id="ufo_service_contract_v2",
        selection_strategy="coverage_and_diversity",
        max_gold_contracts=2,
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="onboarding_bootstrap",
        jobs=[_build_execute_job(), _build_bootstrap_job()],
    )

    final_box, result = runner.run(box)
    bootstrap_response = final_box.get_artifact("generate_ontology_bootstrap.response")

    assert isinstance(bootstrap_response, GenerateOntologyBootstrapJobResponse)
    assert bootstrap_response.base_ontology_id == "ufo_service_contract_v2"
    assert bootstrap_response.selection_strategy == "coverage_and_diversity"
    assert final_box.metadata["ontology_bootstrap_job_id"] == bootstrap_response.job_id
    assert final_box.upstream_jobs["generate_ontology_bootstrap"] == bootstrap_response.job_id
    assert final_box.get_artifact("generate_ontology_bootstrap.job_id") == bootstrap_response.job_id
    assert result.pipeline_name == "onboarding_bootstrap"
    assert final_box.require_run_directory().joinpath("generate_ontology_bootstrap.result.json").exists()


def test_governed_onboarding_cycle_preserves_structural_and_governed_outputs(tmp_path: Path) -> None:
    source_id, file_path, session_id = _prepare_source_and_session(tmp_path)
    box = EricLeaoPipelineFactory.create_governed_onboarding_box(
        source_id=source_id,
        file_paths=[file_path],
        session_id=session_id,
        base_ontology_id="ufo_service_contract_v2",
        selection_strategy="coverage_and_diversity",
        max_gold_contracts=2,
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="governed_onboarding_cycle",
        jobs=[
            _build_execute_job(),
            _build_bootstrap_job(),
            _build_execute_job(
                governed_mode=True,
                job_name="execute_onboarding_governed",
                artifact_prefix="execute_onboarding_governed",
            ),
        ],
    )

    final_box, result = runner.run(box)
    structural = final_box.get_artifact("execute_onboarding.response")
    governed = final_box.get_artifact("execute_onboarding_governed.response")

    assert isinstance(structural, OnboardingJobResponse)
    assert isinstance(governed, OnboardingJobResponse)
    assert structural.governed_mode is False
    assert governed.governed_mode is True
    assert structural.job_id != governed.job_id
    assert final_box.upstream_jobs["execute_onboarding"] == structural.job_id
    assert final_box.upstream_jobs["execute_onboarding_governed"] == governed.job_id
    assert final_box.metadata["execute_onboarding_governed_job_id"] == governed.job_id
    assert final_box.metadata["onboarding_job_id"] == governed.job_id
    assert result.pipeline_name == "governed_onboarding_cycle"
    assert final_box.require_run_directory().joinpath("execute_onboarding_governed.result.json").exists()


def test_semantic_pipeline_shares_state_through_box(tmp_path: Path) -> None:
    source_id, file_path, session_id = _prepare_source_and_session(tmp_path)
    box = EricLeaoPipelineFactory.create_governed_onboarding_box(
        source_id=source_id,
        file_paths=[file_path],
        session_id=session_id,
        base_ontology_id="ufo_service_contract_v2",
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="semantic_pipeline",
        jobs=[
            _build_execute_job(),
            _build_bootstrap_job(),
            _build_execute_job(
                governed_mode=True,
                job_name="execute_onboarding_governed",
                artifact_prefix="execute_onboarding_governed",
            ),
            _build_ufo_job(),
            _build_extract_job(),
            GenerateSemanticBridgeJob(),
            GenerateKnowledgeBaseJob(),
        ],
    )

    final_box, result = runner.run(box)

    assert isinstance(final_box.result, GenerateKnowledgeBaseJobResponse)
    assert final_box.metadata.get("semantic_requirements_job_id")
    assert final_box.metadata.get("semantic_bridge_job_id")
    assert final_box.metadata.get("knowledge_base_job_id")
    assert final_box.metadata.get("knowledge_base_id")
    assert final_box.upstream_jobs.get("extract_semantic_requirements")
    assert final_box.upstream_jobs.get("generate_semantic_bridge")
    assert final_box.upstream_jobs.get("generate_knowledge_base")
    assert result.pipeline_name == "semantic_pipeline"
    assert final_box.require_run_directory().joinpath("generate_knowledge_base.result.json").exists()


def test_answer_pipeline_shares_state_through_box(tmp_path: Path) -> None:
    competency_service = FakeGenerateCompetencyQuestionsService()
    answers_service = FakeGenerateAnswersService()
    source_id, file_path, session_id = _prepare_source_and_session(tmp_path)
    box = EricLeaoPipelineFactory.create_governed_onboarding_box(
        source_id=source_id,
        file_paths=[file_path],
        session_id=session_id,
        base_ontology_id="ufo_service_contract_v2",
    )
    box.answer_options.use_llm_enhancer = False
    runner = EricLeaoPipelineFactory.create_runner(
        name="answer_pipeline",
        jobs=[
            _build_execute_job(),
            _build_bootstrap_job(),
            _build_execute_job(
                governed_mode=True,
                job_name="execute_onboarding_governed",
                artifact_prefix="execute_onboarding_governed",
            ),
            _build_ufo_job(),
            _build_extract_job(),
            GenerateSemanticBridgeJob(),
            GenerateKnowledgeBaseJob(),
            GenerateCompetencyQuestionsJob(service=competency_service),
            _build_ground_job(),
            GenerateAnswersJob(service=answers_service),
        ],
    )

    final_box, result = runner.run(box)

    assert competency_service.last_payload is not None
    assert answers_service.last_payload is not None
    assert answers_service.last_payload.knowledge_base_id == final_box.get_ref("knowledge_base_id")
    assert answers_service.last_payload.semantic_ground_job_id == final_box.get_ref("semantic_ground_job_id")
    assert final_box.metadata.get("competency_questions_job_id")
    assert final_box.metadata.get("semantic_ground_job_id")
    assert final_box.metadata.get("answers_job_id")
    assert final_box.upstream_jobs.get("generate_competency_questions")
    assert final_box.upstream_jobs.get("generate_semantic_ground")
    assert final_box.upstream_jobs.get("generate_answers")
    assert isinstance(final_box.result, GenerateAnswersJobResponse)
    assert result.pipeline_name == "answer_pipeline"
    assert final_box.require_run_directory().joinpath("generate_answers.result.json").exists()


def test_formal_pipeline_shares_state_through_box(tmp_path: Path) -> None:
    source_id, file_path, session_id = _prepare_source_and_session(tmp_path)
    box = EricLeaoPipelineFactory.create_onboarding_bootstrap_box(
        source_id=source_id,
        file_paths=[file_path],
        session_id=session_id,
        base_ontology_id="ufo_service_contract_v2",
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="formal_pipeline",
        jobs=[_build_execute_job(), _build_bootstrap_job(), _build_ufo_job()],
    )

    final_box, result = runner.run(box)
    ufo_response = final_box.get_artifact("generate_ufo_projection.response")

    assert isinstance(ufo_response, GenerateUfoProjectionJobResponse)
    assert final_box.metadata["ufo_projection_job_id"] == ufo_response.job_id
    assert final_box.upstream_jobs["generate_ufo_projection"] == ufo_response.job_id
    assert final_box.get_artifact("generate_ufo_projection.job_id") == ufo_response.job_id
    assert result.pipeline_name == "formal_pipeline"
    assert final_box.require_run_directory().joinpath("generate_ufo_projection.result.json").exists()
