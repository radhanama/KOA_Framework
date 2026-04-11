"""QueryEngineJob — initialise the hybrid conversational query engine."""

import logging

from koa_framework.pipeline.job import Job
from koa_framework.pipeline.box import Box
from koa_framework.query.hybrid_engine import HybridEngine
from koa_framework.query.clarification_engine import (
    ClarificationEngine,
    ConversationalQueryEngine,
)

logger = logging.getLogger(__name__)


class QueryEngineJob(Job):
    """
    Initialise the hybrid query engine with clarification support.

    Expects in Box:
        - artifacts['persister']:       Persister with loaded knowledge
        - semantic_bridge_file:         path to the semantic bridge
        - use_local_llm (optional):     whether to use a local LLM
        - gemini_model (optional):      Gemini model name
        - gemini_api_key_env (optional): env-var name for the API key
    """

    def __init__(self):
        pass

    def validate(self, box: Box) -> bool:
        """Return *True* when a persister and semantic bridge file exist."""
        has_persister = "persister" in box.artifacts
        has_bridge = bool(getattr(box, "semantic_bridge_file", None))
        return has_persister and has_bridge

    def execute(self, box: Box) -> Box:
        """Build HybridEngine → ClarificationEngine → ConversationalQueryEngine."""
        logger.info("Executing Query Engine Job...")

        hybrid_engine = self._build_hybrid_engine(box)
        clarification_engine = self._build_clarification_engine(box)
        conversational_engine = ConversationalQueryEngine(
            hybrid_engine=hybrid_engine,
            clarification_engine=clarification_engine,
        )

        box.artifacts["hybrid_engine"] = hybrid_engine
        box.artifacts["clarification_engine"] = clarification_engine
        box.artifacts["query_engine"] = conversational_engine

        logger.info("Conversational Query Engine initialized and added to artifacts.")
        logger.info("Query Engine Job finished.")
        return box

    # ── Private helpers ───────────────────────────────────────────────────

    @staticmethod
    def _build_hybrid_engine(box: Box) -> HybridEngine:
        """Create a HybridEngine and load knowledge + semantic bridge."""
        persister = box.artifacts["persister"]
        all_knowledge = persister.load_all()

        keyword_map = getattr(box, "keyword_map", None)
        engine = HybridEngine(keyword_map=keyword_map)
        engine.load_knowledge(all_knowledge)
        engine.load_semantic_bridge(box.semantic_bridge_file)
        return engine

    @staticmethod
    def _build_clarification_engine(box: Box) -> ClarificationEngine:
        """Create a ClarificationEngine from box attributes."""
        return ClarificationEngine(
            semantic_requirements_file=box.artifacts.get(
                "semantic_requirements_file",
                getattr(box, "semantic_requirements_file", None),
            ),
            use_local_llm=box.artifacts.get("use_local_llm", getattr(box, "use_local_llm", False)),
            gemini_model=box.artifacts.get(
                "gemini_model",
                getattr(box, "gemini_model", "gemini-2.0-flash-lite"),
            ),
            api_key_env=box.artifacts.get(
                "gemini_api_key_env",
                getattr(box, "gemini_api_key_env", "GOOGLE_API_KEY"),
            ),
        )
