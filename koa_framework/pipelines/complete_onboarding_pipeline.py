"""
KOA Framework - Complete Onboarding Pipeline

Pipeline completo que executa todo o fluxo de onboarding do KOA:
1. Extração de documentos (Notebook 1)
2. Bootstrap da ontologia (Notebook 2)
3. Onboarding guiado pelo bootstrap (Notebook 3)
4. Ontology Grounding genérico — 0..N ontologias via ``ontology_configs`` (Notebook 4)
5. Unpacking semântico (Notebook 5)
6. Geração da ponte semântica (Notebook 6)
7. Sistema de queries com clarificação (Notebook 7)

Uso:
    from koa_framework.pipelines.complete_onboarding_pipeline import CompleteOnboardingPipeline
    
    pipeline = CompleteOnboardingPipeline(
        input_dir="./contratos",
        output_dir="./modelos",
        competency_questions_file="./questions.txt",
        ontology_configs=[
            {"name": "UFO", "source": "data/modelos/UFO.pl", "domain": "legal"},
        ],
    )
    
    result = pipeline.run()
"""

from pathlib import Path
from typing import Optional, Dict, List, Any
from dataclasses import dataclass

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.pipeline import Pipeline
from koa_framework.pipeline.jobs.onboarding_job import OnboardingJob
from koa_framework.pipeline.jobs.ontology_bootstrap_job import OntologyBootstrapJob
from koa_framework.pipeline.jobs.bootstrap_guided_onboarding_job import BootstrapGuidedOnboardingJob
from koa_framework.pipeline.jobs.generic_ontology_grounding_job import GenericOntologyGroundingJob
from koa_framework.pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob
from koa_framework.pipeline.prompt_cache import PromptCache


@dataclass
class OnboardingResult:
    """Resultado do pipeline de onboarding completo"""
    
    # Arquivos gerados
    ontology_bootstrap_file: str
    semantic_requirements_file: str
    semantic_bridge_file: str
    prolog_models: list[str]
    
    # Artefatos em memória
    query_engine: Any
    clarification_engine: Any
    
    # Estatísticas
    documents_processed: int
    competency_questions_count: int
    
    def __repr__(self):
        return (
            f"OnboardingResult(\n"
            f"  documents_processed={self.documents_processed},\n"
            f"  competency_questions={self.competency_questions_count},\n"
            f"  ontology_bootstrap={self.ontology_bootstrap_file},\n"
            f"  semantic_requirements={self.semantic_requirements_file},\n"
            f"  semantic_bridge={self.semantic_bridge_file}\n"
            f")"
        )


class CompleteOnboardingPipeline:
    """
    Pipeline completo de onboarding do KOA Framework.
    
    Executa todas as etapas do framework:
    1. **Onboarding Inicial**: Extrai conhecimento de documentos
    2. **Bootstrap de Ontologia**: Cria TBox (schema OWL)
    3. **Onboarding Guiado**: Re-processa com estrutura consistente
    4. **Ontology Grounding**: Grounding ontológico genérico (0..N ontologias, via ``ontology_configs``)
    5. **Unpacking Semântico**: Estrutura perguntas de competência
    6. **Ponte Semântica**: Mapeia perguntas para ontologia
    7. **Query Engine**: Sistema de Q&A com clarificação
    """
    
    def __init__(
        self,
        input_dir: str,
        output_dir: str,
        competency_questions_file: str = "",
        domain: str = "contracts",
        language: str = "pt",
        use_local_llm: bool = False,
        gemini_model: Optional[str] = None,
        gemini_api_key_env: str = "GOOGLE_API_KEY",
        ufo_ontology_file: Optional[str] = None,
        llm_model=None,
        llm_model_name: Optional[str] = None,
        ollama_model: Optional[str] = None,
        ontology_configs: Optional[List[Dict[str, str]]] = None,
        prompt_cache: Optional[PromptCache] = None,
    ):
        """
        Args:
            input_dir: Diretório com documentos de entrada (.txt)
            output_dir: Diretório para salvar artefatos gerados (.pl)
            competency_questions_file: Arquivo com perguntas de competência
            domain: Domínio semântico (padrão: "contracts")
            language: Código de idioma (padrão: "pt")
            use_local_llm: Se True, usa LLM local (Ollama)
            gemini_model: Nome do modelo Gemini (fallback)
            ufo_ontology_file: Caminho para ontologia UFO base
            llm_model: Pre-configured model object with .generate_content()
            llm_model_name: Model name string (for logging/config)
            ollama_model: Ollama model name (used if use_local_llm=True and no llm_model)
            ontology_configs: Optional list of ontology dicts for generic grounding.
                Each dict creates a ``GenericOntologyGroundingJob`` instance.
                Each dict must have ``name`` and ``source``; ``domain`` is optional.
                When omitted, the grounding step is simply skipped.
            prompt_cache: Optional ``PromptCache`` to pass to grounding jobs.
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.competency_questions_file = competency_questions_file
        self.domain = domain
        self.language = language
        self.use_local_llm = use_local_llm
        self.gemini_model = gemini_model
        self.gemini_api_key_env = gemini_api_key_env
        self.ufo_ontology_file = ufo_ontology_file
        self.ollama_model = ollama_model or "qwen2.5:3b"
        self.ontology_configs = ontology_configs
        self.prompt_cache = prompt_cache
        
        # Resolve the LLM model object
        self.llm_model = llm_model
        if self.llm_model is None and self.use_local_llm:
            from koa_framework.llm.ollama_model import OllamaModel
            self.llm_model = OllamaModel(model_name=self.ollama_model)
        
        self.llm_model_name = llm_model_name or (
            self.ollama_model if self.use_local_llm
            else (gemini_model or "gemini-2.0-flash-lite")
        )
        
        # Criar diretório de saída se não existir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Construir pipeline
        self.pipeline = self._build_pipeline()
    
    def _build_pipeline(self) -> Pipeline:
        """Constrói o pipeline com todas as etapas.

        When ``ontology_configs`` is provided, one
        ``GenericOntologyGroundingJob`` is created per ontology config.
        When omitted, the grounding step is skipped.
        """
        
        jobs = [
            # Onboarding inicial (Notebook 1)
            OnboardingJob(),
            
            # Bootstrap da ontologia (Notebook 2) — pure Python
            OntologyBootstrapJob(),
            
            # Onboarding guiado pelo bootstrap (Notebook 3)
            BootstrapGuidedOnboardingJob(),
        ]

        if self.ontology_configs:
            # Generic grounding — one job per ontology
            for cfg in self.ontology_configs:
                jobs.append(
                    GenericOntologyGroundingJob(
                        self.llm_model,
                        ontology_name=cfg["name"],
                        ontology_source=cfg["source"],
                        domain_hint=cfg.get("domain", ""),
                        prompt_cache=self.prompt_cache,
                    )
                )
        # When no ontology_configs, grounding is simply skipped

        jobs.extend([
            # Unpacking semântico (Notebook 5)
            SemanticUnpackingJob(),
            
            # Ponte semântica (Notebook 6)
            SemanticBridgeJob(),
        ])
        
        return Pipeline(jobs=jobs)
    
    def run(self, initial_box: Optional[Box] = None) -> Box:
        """
        Executa o pipeline completo.
        
        Args:
            initial_box: Box inicial (opcional, cria um vazio se não fornecido)
        
        Returns:
            Box com todos os artefatos gerados
        """
        if initial_box is None:
            initial_box = Box()
        
        # Configurar Box com parâmetros do pipeline
        initial_box.input_dir = str(self.input_dir)
        initial_box.output_dir = str(self.output_dir)
        initial_box.competency_questions_file = str(self.competency_questions_file) if self.competency_questions_file else None
        initial_box.domain = self.domain
        initial_box.language = self.language
        initial_box.use_local_llm = self.use_local_llm

        # LLM model — provider-agnostic
        if self.llm_model is not None:
            initial_box.llm_model = self.llm_model
        if self.llm_model_name:
            initial_box.llm_model_name = self.llm_model_name

        if self.gemini_model:
            initial_box.gemini_model = self.gemini_model
        if self.gemini_api_key_env:
            initial_box.gemini_api_key_env = self.gemini_api_key_env
        if self.ufo_ontology_file:
            initial_box.ufo_ontology_file = self.ufo_ontology_file
        
        # Executar pipeline
        result_box = self.pipeline.run(initial_box)
        
        return result_box
    
    def run_partial(self, until_step: int) -> Box:
        """
        Executa parcialmente até determinada etapa.
        
        Args:
            until_step: Número da etapa (1-6)
                1: Onboarding inicial
                2: Bootstrap ontologia (pure Python)
                3: Onboarding guiado
                4: Ontology Grounding (se configurado)
                5: Unpacking semântico
                6: Ponte semântica
        
        Returns:
            Box com resultado parcial
        """
        if not 1 <= until_step <= 6:
            raise ValueError("until_step deve estar entre 1 e 6")
        
        # Criar Box inicial configurado
        initial_box = Box()
        initial_box.input_dir = str(self.input_dir)
        initial_box.output_dir = str(self.output_dir)
        initial_box.competency_questions_file = str(self.competency_questions_file) if self.competency_questions_file else None
        initial_box.domain = self.domain
        initial_box.language = self.language
        initial_box.use_local_llm = self.use_local_llm

        # LLM model — provider-agnostic
        if self.llm_model is not None:
            initial_box.llm_model = self.llm_model
        if self.llm_model_name:
            initial_box.llm_model_name = self.llm_model_name

        if self.gemini_model:
            initial_box.gemini_model = self.gemini_model
        if self.gemini_api_key_env:
            initial_box.gemini_api_key_env = self.gemini_api_key_env
        if self.ufo_ontology_file:
            initial_box.ufo_ontology_file = self.ufo_ontology_file
        
        # Executar apenas os jobs necessários
        partial_jobs = self.pipeline.jobs[:until_step]
        partial_pipeline = Pipeline(jobs=partial_jobs)
        
        return partial_pipeline.run(initial_box)


def create_pipeline(
    input_dir: str,
    output_dir: str,
    competency_questions_file: str = "",
    **kwargs
) -> CompleteOnboardingPipeline:
    """
    Função conveniente para criar pipeline completo.
    
    Args:
        input_dir: Diretório com documentos
        output_dir: Diretório de saída
        competency_questions_file: Arquivo com perguntas
        **kwargs: Parâmetros adicionais para CompleteOnboardingPipeline
            (llm_model, llm_model_name, ollama_model, use_local_llm, etc.)
    
    Returns:
        CompleteOnboardingPipeline configurado
    """
    # Remove params not accepted by CompleteOnboardingPipeline
    kwargs.pop("custom_prompt", None)
    kwargs.pop("bootstrap_guided_prompt", None)

    return CompleteOnboardingPipeline(
        input_dir=input_dir,
        output_dir=output_dir,
        competency_questions_file=competency_questions_file,
        **kwargs
    )


# Exemplo de uso
if __name__ == "__main__":
    # Criar pipeline
    pipeline = create_pipeline(
        input_dir="./contratos",
        output_dir="./modelos",
        competency_questions_file="./questions.txt"
    )
    
    # Executar completo
    result = pipeline.run()
    print(result)
    
    # Ou executar parcial (até bootstrap, por exemplo)
    partial_result = pipeline.run_partial(until_step=2)
    print(f"Bootstrap gerado: {partial_result.ontology_bootstrap_file}")
