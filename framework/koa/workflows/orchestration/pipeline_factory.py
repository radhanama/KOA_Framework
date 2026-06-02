from __future__ import annotations

from app.workflows.pipeline import Pipeline, PipelineBox, PipelineRunner


class EricLeaoPipelineFactory:
    """Central place to assemble named v2 pipelines."""

    @staticmethod
    def create_pipeline(name: str, jobs: list | None = None) -> Pipeline:
        return Pipeline(jobs=jobs or [], name=name)

    @staticmethod
    def create_runner(name: str, jobs: list | None = None) -> PipelineRunner:
        return PipelineRunner(EricLeaoPipelineFactory.create_pipeline(name=name, jobs=jobs))

    @staticmethod
    def create_onboarding_box(
        source_id: str,
        file_paths: list[str] | None = None,
        session_id: str | None = None,
        *,
        governed_mode: bool = False,
        use_llm_disambiguation: bool = True,
        disambiguation_mode: str = "auto",
        ontology_bootstrap_job_id: str | None = None,
    ) -> PipelineBox:
        box = PipelineBox(
            source_id=source_id,
            file_paths=list(file_paths or []),
            session_id=session_id,
        )
        box.onboarding_options.governed_mode = governed_mode
        box.onboarding_options.use_llm_disambiguation = use_llm_disambiguation
        box.onboarding_options.disambiguation_mode = disambiguation_mode
        box.metadata["governed_mode"] = governed_mode
        box.metadata["use_llm_disambiguation"] = use_llm_disambiguation
        box.metadata["disambiguation_mode"] = disambiguation_mode
        if ontology_bootstrap_job_id:
            box.set_ref("ontology_bootstrap_job_id", ontology_bootstrap_job_id)
        return box

    @staticmethod
    def create_onboarding_bootstrap_box(
        source_id: str,
        file_paths: list[str] | None = None,
        session_id: str | None = None,
        *,
        base_ontology_id: str = "ufo_service_contract_v2",
        selection_strategy: str = "coverage_and_diversity",
        max_gold_contracts: int = 3,
        governed_mode: bool = False,
        use_llm_disambiguation: bool = True,
        disambiguation_mode: str = "auto",
    ) -> PipelineBox:
        box = EricLeaoPipelineFactory.create_onboarding_box(
            source_id=source_id,
            file_paths=file_paths,
            session_id=session_id,
            governed_mode=governed_mode,
            use_llm_disambiguation=use_llm_disambiguation,
            disambiguation_mode=disambiguation_mode,
        )
        box.bootstrap_options.base_ontology_id = base_ontology_id
        box.bootstrap_options.selection_strategy = selection_strategy
        box.bootstrap_options.max_gold_contracts = max_gold_contracts
        box.metadata["base_ontology_id"] = base_ontology_id
        box.metadata["selection_strategy"] = selection_strategy
        box.metadata["max_gold_contracts"] = max_gold_contracts
        return box

    @staticmethod
    def create_governed_onboarding_box(
        source_id: str,
        file_paths: list[str] | None = None,
        session_id: str | None = None,
        *,
        base_ontology_id: str = "ufo_service_contract_v2",
        selection_strategy: str = "coverage_and_diversity",
        max_gold_contracts: int = 3,
        use_llm_disambiguation: bool = True,
        disambiguation_mode: str = "auto",
    ) -> PipelineBox:
        return EricLeaoPipelineFactory.create_onboarding_bootstrap_box(
            source_id=source_id,
            file_paths=file_paths,
            session_id=session_id,
            base_ontology_id=base_ontology_id,
            selection_strategy=selection_strategy,
            max_gold_contracts=max_gold_contracts,
            governed_mode=False,
            use_llm_disambiguation=use_llm_disambiguation,
            disambiguation_mode=disambiguation_mode,
        )

    @staticmethod
    def create_semantic_box(
        session_id: str,
        onboarding_job_id: str,
        *,
        ontology_bootstrap_job_id: str | None = None,
        ufo_projection_job_id: str | None = None,
        base_ontology_id: str = "ufo_service_contract_v2",
    ) -> PipelineBox:
        box = PipelineBox(session_id=session_id)
        box.set_ref("onboarding_job_id", onboarding_job_id)
        box.bootstrap_options.base_ontology_id = base_ontology_id
        if ontology_bootstrap_job_id:
            box.set_ref("ontology_bootstrap_job_id", ontology_bootstrap_job_id)
        if ufo_projection_job_id:
            box.set_ref("ufo_projection_job_id", ufo_projection_job_id)
        return box

    @staticmethod
    def create_answer_box(
        session_id: str,
        *,
        knowledge_base_id: str,
        ontology_bootstrap_job_id: str,
        ufo_projection_job_id: str,
        semantic_requirements_job_id: str | None = None,
        semantic_bridge_job_id: str | None = None,
        use_llm_enhancer: bool = False,
        enhancement_style: str = "detailed",
    ) -> PipelineBox:
        box = PipelineBox(session_id=session_id)
        box.set_ref("knowledge_base_id", knowledge_base_id)
        box.set_ref("ontology_bootstrap_job_id", ontology_bootstrap_job_id)
        box.set_ref("ufo_projection_job_id", ufo_projection_job_id)
        if semantic_requirements_job_id:
            box.set_ref("semantic_requirements_job_id", semantic_requirements_job_id)
        if semantic_bridge_job_id:
            box.set_ref("semantic_bridge_job_id", semantic_bridge_job_id)
        box.answer_options.use_llm_enhancer = use_llm_enhancer
        box.answer_options.enhancement_style = enhancement_style
        return box

    @staticmethod
    def create_formal_box(
        *,
        onboarding_job_id: str,
        ontology_bootstrap_job_id: str,
        base_ontology_id: str = "ufo_service_contract_v2",
    ) -> PipelineBox:
        box = PipelineBox()
        box.set_ref("onboarding_job_id", onboarding_job_id)
        box.set_ref("ontology_bootstrap_job_id", ontology_bootstrap_job_id)
        box.bootstrap_options.base_ontology_id = base_ontology_id
        return box
