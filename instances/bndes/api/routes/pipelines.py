from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from project.api.dependencies import (
    get_v2_answer_pipeline_service,
    get_v2_formal_pipeline_service,
    get_v2_governed_onboarding_pipeline_service,
    get_v2_onboarding_bootstrap_pipeline_service,
    get_v2_onboarding_pipeline_service,
    get_v2_semantic_pipeline_service,
)
from koa.features.generate_answers.schemas import GenerateAnswersJobResponse
from koa.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
from koa.features.generate_ontology_bootstrap.schemas import GenerateOntologyBootstrapJobResponse
from koa.features.generate_ufo_projection.schemas import GenerateUfoProjectionJobResponse
from koa.features.execute_onboarding.schemas import OnboardingJobResponse
from koa.workflows.orchestration import (
    V2AnswerPipelineService,
    V2FormalPipelineService,
    V2GovernedOnboardingPipelineService,
    V2OnboardingBootstrapPipelineService,
    V2OnboardingPipelineService,
    V2SemanticPipelineService,
)
from koa.workflows.orchestration.pipeline_factory import EricLeaoPipelineFactory


router = APIRouter(prefix="/api/v2/pipelines", tags=["v2-pipelines"])


class V2OnboardingPipelineRequest(BaseModel):
    source_id: str
    file_paths: list[str] = Field(default_factory=list)
    session_id: str | None = None
    use_llm_disambiguation: bool = True
    disambiguation_mode: str = "auto"


class V2OnboardingBootstrapPipelineRequest(V2OnboardingPipelineRequest):
    base_ontology_id: str = "ufo_service_contract_v2"
    selection_strategy: str = "coverage_and_diversity"
    max_gold_contracts: int = 3


class V2FormalPipelineRequest(BaseModel):
    onboarding_job_id: str
    ontology_bootstrap_job_id: str
    base_ontology_id: str = "ufo_service_contract_v2"


class V2SemanticPipelineRequest(BaseModel):
    session_id: str
    onboarding_job_id: str


class V2AnswerPipelineRequest(BaseModel):
    session_id: str
    knowledge_base_id: str
    ontology_bootstrap_job_id: str
    ufo_projection_job_id: str
    semantic_requirements_job_id: str | None = None
    semantic_bridge_job_id: str | None = None
    use_llm_enhancer: bool = False
    enhancement_style: str = "detailed"


@router.post("/onboarding", response_model=OnboardingJobResponse)
def run_onboarding_pipeline(
    payload: V2OnboardingPipelineRequest,
    service: V2OnboardingPipelineService = Depends(get_v2_onboarding_pipeline_service),
) -> OnboardingJobResponse:
    box = EricLeaoPipelineFactory.create_onboarding_box(
        source_id=payload.source_id,
        file_paths=payload.file_paths,
        session_id=payload.session_id,
        use_llm_disambiguation=payload.use_llm_disambiguation,
        disambiguation_mode=payload.disambiguation_mode,
    )
    return service.start_job(box)


@router.post("/onboarding-bootstrap", response_model=GenerateOntologyBootstrapJobResponse)
def run_onboarding_bootstrap_pipeline(
    payload: V2OnboardingBootstrapPipelineRequest,
    service: V2OnboardingBootstrapPipelineService = Depends(
        get_v2_onboarding_bootstrap_pipeline_service
    ),
) -> GenerateOntologyBootstrapJobResponse:
    box = EricLeaoPipelineFactory.create_onboarding_bootstrap_box(
        source_id=payload.source_id,
        file_paths=payload.file_paths,
        session_id=payload.session_id,
        base_ontology_id=payload.base_ontology_id,
        selection_strategy=payload.selection_strategy,
        max_gold_contracts=payload.max_gold_contracts,
        use_llm_disambiguation=payload.use_llm_disambiguation,
        disambiguation_mode=payload.disambiguation_mode,
    )
    return service.start_job(box)


@router.post("/governed-onboarding", response_model=OnboardingJobResponse)
def run_governed_onboarding_pipeline(
    payload: V2OnboardingBootstrapPipelineRequest,
    service: V2GovernedOnboardingPipelineService = Depends(
        get_v2_governed_onboarding_pipeline_service
    ),
) -> OnboardingJobResponse:
    box = EricLeaoPipelineFactory.create_governed_onboarding_box(
        source_id=payload.source_id,
        file_paths=payload.file_paths,
        session_id=payload.session_id,
        base_ontology_id=payload.base_ontology_id,
        selection_strategy=payload.selection_strategy,
        max_gold_contracts=payload.max_gold_contracts,
        use_llm_disambiguation=payload.use_llm_disambiguation,
        disambiguation_mode=payload.disambiguation_mode,
    )
    return service.start_job(box)


@router.post("/formal", response_model=GenerateUfoProjectionJobResponse)
def run_formal_pipeline(
    payload: V2FormalPipelineRequest,
    service: V2FormalPipelineService = Depends(get_v2_formal_pipeline_service),
) -> GenerateUfoProjectionJobResponse:
    box = EricLeaoPipelineFactory.create_formal_box(
        onboarding_job_id=payload.onboarding_job_id,
        ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
        base_ontology_id=payload.base_ontology_id,
    )
    return service.start_job(box)


@router.post("/semantic", response_model=GenerateKnowledgeBaseJobResponse)
def run_semantic_pipeline(
    payload: V2SemanticPipelineRequest,
    service: V2SemanticPipelineService = Depends(get_v2_semantic_pipeline_service),
) -> GenerateKnowledgeBaseJobResponse:
    box = EricLeaoPipelineFactory.create_semantic_box(
        session_id=payload.session_id,
        onboarding_job_id=payload.onboarding_job_id,
    )
    return service.start_job(box)


@router.post("/answers", response_model=GenerateAnswersJobResponse)
def run_answer_pipeline(
    payload: V2AnswerPipelineRequest,
    service: V2AnswerPipelineService = Depends(get_v2_answer_pipeline_service),
) -> GenerateAnswersJobResponse:
    box = EricLeaoPipelineFactory.create_answer_box(
        session_id=payload.session_id,
        knowledge_base_id=payload.knowledge_base_id,
        ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
        ufo_projection_job_id=payload.ufo_projection_job_id,
        semantic_requirements_job_id=payload.semantic_requirements_job_id,
        semantic_bridge_job_id=payload.semantic_bridge_job_id,
        use_llm_enhancer=payload.use_llm_enhancer,
        enhancement_style=payload.enhancement_style,
    )
    return service.start_job(box)
