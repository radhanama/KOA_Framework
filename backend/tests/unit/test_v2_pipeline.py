from datetime import datetime, timezone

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


def test_execute_onboarding_job_reuses_v1_service_and_persists_result() -> None:
    service = FakeExecuteOnboardingService()
    box = EricLeaoPipelineFactory.create_onboarding_box(
        source_id="source-1",
        session_id="session-123",
        governed_mode=True,
        ontology_bootstrap_job_id="bootstrap-1",
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="execute_onboarding",
        jobs=[ExecuteOnboardingJob(service=service)],
    )

    final_box, result = runner.run(box)

    assert service.last_payload is not None
    assert service.last_payload.source_id == "source-1"
    assert service.last_payload.session_id == "session-123"
    assert service.last_payload.governed_mode is True
    assert service.last_payload.ontology_bootstrap_job_id == "bootstrap-1"
    assert isinstance(final_box.result, OnboardingJobResponse)
    assert final_box.metadata["onboarding_job_id"] == "job-governed-1"
    assert final_box.upstream_jobs["execute_onboarding"] == "job-governed-1"
    assert final_box.get_artifact("execute_onboarding.job_id") == "job-governed-1"
    assert result.pipeline_name == "execute_onboarding"
    assert final_box.require_run_directory().joinpath("execute_onboarding.result.json").exists()


def test_onboarding_and_bootstrap_jobs_share_state_through_box() -> None:
    onboarding_service = FakeExecuteOnboardingService()
    bootstrap_service = FakeGenerateOntologyBootstrapService()
    box = EricLeaoPipelineFactory.create_onboarding_bootstrap_box(
        source_id="source-1",
        session_id="session-123",
        base_ontology_id="ufo_service_contract_v2",
        selection_strategy="coverage_and_diversity",
        max_gold_contracts=2,
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="onboarding_bootstrap",
        jobs=[
            ExecuteOnboardingJob(service=onboarding_service),
            GenerateOntologyBootstrapJob(service=bootstrap_service),
        ],
    )

    final_box, result = runner.run(box)

    assert onboarding_service.last_payload is not None
    assert bootstrap_service.last_payload is not None
    assert bootstrap_service.last_payload.onboarding_job_id == "job-structural-1"
    assert bootstrap_service.last_payload.base_ontology_id == "ufo_service_contract_v2"
    assert bootstrap_service.last_payload.selection_strategy == "coverage_and_diversity"
    assert bootstrap_service.last_payload.max_gold_contracts == 2
    assert final_box.metadata["ontology_bootstrap_job_id"] == "bootstrap-123"
    assert final_box.upstream_jobs["generate_ontology_bootstrap"] == "bootstrap-123"
    assert final_box.get_artifact("generate_ontology_bootstrap.job_id") == "bootstrap-123"
    assert isinstance(final_box.result, GenerateOntologyBootstrapJobResponse)
    assert result.pipeline_name == "onboarding_bootstrap"
    assert final_box.require_run_directory().joinpath(
        "generate_ontology_bootstrap.result.json"
    ).exists()


def test_governed_onboarding_cycle_preserves_structural_and_governed_outputs() -> None:
    onboarding_service = FakeExecuteOnboardingService()
    bootstrap_service = FakeGenerateOntologyBootstrapService()
    box = EricLeaoPipelineFactory.create_governed_onboarding_box(
        source_id="source-1",
        session_id="session-123",
        base_ontology_id="ufo_service_contract_v2",
        selection_strategy="coverage_and_diversity",
        max_gold_contracts=2,
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="governed_onboarding_cycle",
        jobs=[
            ExecuteOnboardingJob(service=onboarding_service),
            GenerateOntologyBootstrapJob(service=bootstrap_service),
            ExecuteOnboardingJob(
                service=onboarding_service,
                job_name="execute_onboarding_governed",
                artifact_prefix="execute_onboarding_governed",
                governed_mode=True,
            ),
        ],
    )

    final_box, result = runner.run(box)

    assert len(onboarding_service.payloads) == 2
    assert onboarding_service.payloads[0].governed_mode is False
    assert onboarding_service.payloads[1].governed_mode is True
    assert onboarding_service.payloads[1].ontology_bootstrap_job_id == "bootstrap-123"
    assert bootstrap_service.last_payload.onboarding_job_id == "job-structural-1"
    assert final_box.upstream_jobs["execute_onboarding"] == "job-structural-1"
    assert final_box.upstream_jobs["generate_ontology_bootstrap"] == "bootstrap-123"
    assert final_box.upstream_jobs["execute_onboarding_governed"] == "job-governed-2"
    assert final_box.get_artifact("execute_onboarding.job_id") == "job-structural-1"
    assert final_box.get_artifact("execute_onboarding_governed.job_id") == "job-governed-2"
    assert final_box.metadata["execute_onboarding_governed_job_id"] == "job-governed-2"
    assert isinstance(final_box.result, OnboardingJobResponse)
    assert final_box.result.governed_mode is True
    assert result.pipeline_name == "governed_onboarding_cycle"
    assert final_box.require_run_directory().joinpath(
        "execute_onboarding_governed.result.json"
    ).exists()


def test_semantic_pipeline_shares_state_through_box() -> None:
    requirements_service = FakeExtractSemanticRequirementsService()
    bridge_service = FakeGenerateSemanticBridgeService()
    knowledge_base_service = FakeGenerateKnowledgeBaseService()
    box = EricLeaoPipelineFactory.create_semantic_box(
        session_id="session-123",
        onboarding_job_id="job-governed-2",
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="semantic_pipeline",
        jobs=[
            ExtractSemanticRequirementsJob(service=requirements_service),
            GenerateSemanticBridgeJob(service=bridge_service),
            GenerateKnowledgeBaseJob(service=knowledge_base_service),
        ],
    )

    final_box, result = runner.run(box)

    assert requirements_service.last_payload is not None
    assert bridge_service.last_payload is not None
    assert knowledge_base_service.last_payload is not None
    assert requirements_service.last_payload.session_id == "session-123"
    assert requirements_service.last_payload.onboarding_job_id == "job-governed-2"
    assert bridge_service.last_payload.semantic_requirements_job_id == "requirements-123"
    assert knowledge_base_service.last_payload.onboarding_job_id == "job-governed-2"
    assert knowledge_base_service.last_payload.semantic_bridge_job_id == "bridge-123"
    assert final_box.metadata["semantic_requirements_job_id"] == "requirements-123"
    assert final_box.metadata["semantic_bridge_job_id"] == "bridge-123"
    assert final_box.metadata["knowledge_base_job_id"] == "kb-job-123"
    assert final_box.metadata["knowledge_base_id"] == "kb-123"
    assert final_box.upstream_jobs["extract_semantic_requirements"] == "requirements-123"
    assert final_box.upstream_jobs["generate_semantic_bridge"] == "bridge-123"
    assert final_box.upstream_jobs["generate_knowledge_base"] == "kb-job-123"
    assert isinstance(final_box.result, GenerateKnowledgeBaseJobResponse)
    assert result.pipeline_name == "semantic_pipeline"
    assert final_box.require_run_directory().joinpath(
        "generate_knowledge_base.result.json"
    ).exists()


def test_answer_pipeline_shares_state_through_box() -> None:
    competency_service = FakeGenerateCompetencyQuestionsService()
    semantic_ground_service = FakeGenerateSemanticGroundService()
    answers_service = FakeGenerateAnswersService()
    box = EricLeaoPipelineFactory.create_answer_box(
        session_id="session-123",
        knowledge_base_id="kb-123",
        ontology_bootstrap_job_id="bootstrap-123",
        ufo_projection_job_id="ufo-123",
        semantic_requirements_job_id="requirements-123",
        semantic_bridge_job_id="bridge-123",
        use_llm_enhancer=False,
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="answer_pipeline",
        jobs=[
            GenerateCompetencyQuestionsJob(service=competency_service),
            GenerateSemanticGroundJob(service=semantic_ground_service),
            GenerateAnswersJob(service=answers_service),
        ],
    )

    final_box, result = runner.run(box)

    assert competency_service.last_payload is not None
    assert semantic_ground_service.last_payload is not None
    assert answers_service.last_payload is not None
    assert competency_service.last_payload.knowledge_base_id == "kb-123"
    assert semantic_ground_service.last_payload.knowledge_base_id == "kb-123"
    assert semantic_ground_service.last_payload.ontology_bootstrap_job_id == "bootstrap-123"
    assert semantic_ground_service.last_payload.ufo_projection_job_id == "ufo-123"
    assert answers_service.last_payload.knowledge_base_id == "kb-123"
    assert answers_service.last_payload.competency_questions_job_id == "cq-123"
    assert answers_service.last_payload.semantic_ground_job_id == "ground-123"
    assert final_box.metadata["competency_questions_job_id"] == "cq-123"
    assert final_box.metadata["semantic_ground_job_id"] == "ground-123"
    assert final_box.metadata["answers_job_id"] == "answers-123"
    assert final_box.upstream_jobs["generate_competency_questions"] == "cq-123"
    assert final_box.upstream_jobs["generate_semantic_ground"] == "ground-123"
    assert final_box.upstream_jobs["generate_answers"] == "answers-123"
    assert isinstance(final_box.result, GenerateAnswersJobResponse)
    assert result.pipeline_name == "answer_pipeline"
    assert final_box.require_run_directory().joinpath(
        "generate_answers.result.json"
    ).exists()


def test_formal_pipeline_shares_state_through_box() -> None:
    ufo_service = FakeGenerateUfoProjectionService()
    box = EricLeaoPipelineFactory.create_formal_box(
        onboarding_job_id="job-governed-2",
        ontology_bootstrap_job_id="bootstrap-123",
        base_ontology_id="ufo_service_contract_v2",
    )
    runner = EricLeaoPipelineFactory.create_runner(
        name="formal_pipeline",
        jobs=[GenerateUfoProjectionJob(service=ufo_service)],
    )

    final_box, result = runner.run(box)

    assert ufo_service.last_payload is not None
    assert ufo_service.last_payload.onboarding_job_id == "job-governed-2"
    assert ufo_service.last_payload.ontology_bootstrap_job_id == "bootstrap-123"
    assert ufo_service.last_payload.base_ontology_id == "ufo_service_contract_v2"
    assert final_box.metadata["ufo_projection_job_id"] == "ufo-123"
    assert final_box.upstream_jobs["generate_ufo_projection"] == "ufo-123"
    assert final_box.get_artifact("generate_ufo_projection.job_id") == "ufo-123"
    assert isinstance(final_box.result, GenerateUfoProjectionJobResponse)
    assert result.pipeline_name == "formal_pipeline"
    assert final_box.require_run_directory().joinpath(
        "generate_ufo_projection.result.json"
    ).exists()
