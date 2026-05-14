"""FastAPI entrypoint for the BNDES KOA project.

Lives in the project layer (not the framework) — wires project-specific
routes, BNDES case data, and the framework's lifespan hooks (artifact
store, persister, stage listeners) into a runnable FastAPI app.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from project.api.routes.analyze_data_sources import router as analyze_data_sources_router
from project.api.routes.epistemic_clarification_cycle import router as epistemic_clarification_cycle_router
from project.api.routes.execute_onboarding import router as execute_onboarding_router
from project.api.routes.extract_semantic_requirements import router as extract_semantic_requirements_router
from project.api.routes.extract_user_intent import router as extract_user_intent_router
from project.api.routes.formal_ontology import router as formal_ontology_router
from project.api.routes.generate_answers import router as generate_answers_router
from project.api.routes.generate_competency_questions import router as generate_competency_questions_router
from project.api.routes.generate_decision_consistency import router as generate_decision_consistency_router
from project.api.routes.generate_decision_explanations import router as generate_decision_explanations_router
from project.api.routes.generate_decision_list import router as generate_decision_list_router
from project.api.routes.generate_decision_logic import router as generate_decision_logic_router
from project.api.routes.generate_knowledge_base import router as generate_knowledge_base_router
from project.api.routes.generate_ontology_bootstrap import router as generate_ontology_bootstrap_router
from project.api.routes.generate_semantic_bridge import router as generate_semantic_bridge_router
from project.api.routes.generate_semantic_ground import router as generate_semantic_ground_router
from project.api.routes.generate_ufo_projection import router as generate_ufo_projection_router
from project.api.routes.knowledge_base import router as knowledge_base_router
from project.api.routes.koa_pipeline import router as koa_pipeline_router
from project.api.routes.multiple_data_sources import router as multiple_data_sources_router
from project.api.routes.pipelines import router as pipelines_router
from project.api.routes.user_information_needs import router as user_information_needs_router

from app.core.artifact_store import get_artifact_store
from app.core.config import get_settings
from app.core.persistence import get_persister
from app.workflows.pipeline.box import PipelineBox

from app.shared.cases.bndes.box_setup import populate_box_with_bndes_case


settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI):  # noqa: ARG001 - FastAPI contract
    store = get_artifact_store()
    PipelineBox.add_stage_listener(get_persister().persist)
    PipelineBox.add_artifact_listener(store.save)
    # Install BNDES case-specific defaults into every Box built during this
    # process. Other instances install their own hook (e.g. QuemPUC uses an
    # explicit setup job instead of a class-level hook).
    PipelineBox.add_post_init_hook(populate_box_with_bndes_case)
    yield
    store.close()
    get_persister().close()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "app_name": settings.app_name,
        "version": settings.app_version,
    }


app.include_router(pipelines_router)
app.include_router(execute_onboarding_router)
app.include_router(generate_ontology_bootstrap_router)
app.include_router(generate_ufo_projection_router)
app.include_router(extract_semantic_requirements_router)
app.include_router(generate_semantic_bridge_router)
app.include_router(generate_knowledge_base_router)
app.include_router(generate_semantic_ground_router)
app.include_router(formal_ontology_router)
app.include_router(multiple_data_sources_router)
app.include_router(user_information_needs_router)
app.include_router(knowledge_base_router)
app.include_router(extract_user_intent_router)
app.include_router(generate_decision_logic_router)
app.include_router(analyze_data_sources_router)
app.include_router(generate_competency_questions_router)
app.include_router(generate_answers_router)
app.include_router(generate_decision_list_router)
app.include_router(generate_decision_explanations_router)
app.include_router(generate_decision_consistency_router)
app.include_router(epistemic_clarification_cycle_router)
app.include_router(koa_pipeline_router)
