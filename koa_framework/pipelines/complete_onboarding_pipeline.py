"""
KOA Framework - Complete Onboarding Pipeline

Pipeline completo que executa todo o fluxo de onboarding do KOA:
1. Extração de documentos (Notebook 1)
2. Bootstrap da ontologia (Notebook 2)
3. Onboarding guiado pelo bootstrap (Notebook 3)
4. Unpacking semântico (Notebook 4)
5. Geração da ponte semântica (Notebook 5)
6. Sistema de queries com clarificação (Notebook 6)

Uso:
    from koa_framework.pipelines.complete_onboarding_pipeline import CompleteOnboardingPipeline
    
    pipeline = CompleteOnboardingPipeline(
        input_dir="./contratos",
        output_dir="./modelos",
        competency_questions_file="./questions.txt"
    )
    
    result = pipeline.run()
"""

from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass

from koa_framework.pipeline.box import Box
from koa_framework.pipeline.pipeline import Pipeline
from koa_framework.pipeline.jobs.onboarding_job import OnboardingJob
from koa_framework.pipeline.jobs.ontology_bootstrap_job import OntologyBootstrapJob
from koa_framework.pipeline.jobs.bootstrap_guided_onboarding_job import BootstrapGuidedOnboardingJob
from koa_framework.pipeline.jobs.semantic_unpacking_job import SemanticUnpackingJob
from koa_framework.pipeline.jobs.semantic_bridge_job import SemanticBridgeJob
from koa_framework.pipeline.jobs.query_engine_job import QueryEngineJob
from koa_framework.persistence.persister import Persister
from koa_framework.persistence.prolog_persister import PrologPersister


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
    4. **Unpacking Semântico**: Estrutura perguntas de competência
    5. **Ponte Semântica**: Mapeia perguntas para ontologia
    6. **Query Engine**: Sistema de Q&A com clarificação
    """
    
    def __init__(
        self,
        input_dir: str,
        output_dir: str,
        competency_questions_file: str,
        domain: str = "contracts",
        language: str = "pt",
        persister: Optional[Persister] = None,
        use_local_llm: bool = False,
        custom_prompt: Optional[str] = None,
        bootstrap_guided_prompt: Optional[str] = None,
        semantic_bridge_mode: Optional[str] = None,
        gemini_model: Optional[str] = None,
        gemini_api_key_env: str = "GOOGLE_API_KEY",
        ollama_model: Optional[str] = None,
    ):
        """
        Args:
            input_dir: Diretório com documentos de entrada
            output_dir: Diretório para salvar artefatos
            competency_questions_file: Arquivo com perguntas de competência
            domain: Domínio semântico (padrão: "contracts")
            language: Código de idioma (padrão: "pt")
            persister: Backend de persistência (padrão: PrologPersister)
            use_local_llm: Se True, usa LLM local (padrão: False)
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.competency_questions_file = Path(competency_questions_file)
        self.domain = domain
        self.language = language
        self.use_local_llm = use_local_llm

        # Optional knobs for notebook-parity behavior
        self.custom_prompt = custom_prompt
        self.bootstrap_guided_prompt = bootstrap_guided_prompt
        self.semantic_bridge_mode = semantic_bridge_mode
        self.gemini_model = gemini_model
        self.gemini_api_key_env = gemini_api_key_env
        self.ollama_model = ollama_model
        
        # Criar diretório de saída se não existir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Configurar persister
        if persister is None:
            persister = PrologPersister(str(self.output_dir))
        self.persister = persister
        
        # Construir pipeline
        self.pipeline = self._build_pipeline()
    
    def _build_pipeline(self) -> Pipeline:
        """Constrói o pipeline com todas as etapas"""
        
        jobs = [
            # Etapa 1: Onboarding inicial (Notebook 1)
            OnboardingJob(),
            
            # Etapa 2: Bootstrap da ontologia (Notebook 2)
            OntologyBootstrapJob(),
            
            # Etapa 3: Onboarding guiado pelo bootstrap (Notebook 3)
            BootstrapGuidedOnboardingJob(),
            
            # Etapa 4: Unpacking semântico (Notebook 4)
            SemanticUnpackingJob(),
            
            # Etapa 5: Ponte semântica (Notebook 5)
            SemanticBridgeJob(),
            
            # Etapa 6: Query engine com clarificação (Notebook 6)
            QueryEngineJob()
        ]
        
        return Pipeline(jobs=jobs)
    
    def run(self, initial_box: Optional[Box] = None) -> OnboardingResult:
        """
        Executa o pipeline completo.
        
        Args:
            initial_box: Box inicial (opcional, cria um vazio se não fornecido)
        
        Returns:
            OnboardingResult com todos os artefatos gerados
        """
        if initial_box is None:
            initial_box = Box()
        
        # Configurar Box com parâmetros do pipeline
        initial_box.input_dir = str(self.input_dir)
        initial_box.output_dir = str(self.output_dir)
        initial_box.competency_questions_file = str(self.competency_questions_file)
        initial_box.domain = self.domain
        initial_box.language = self.language
        initial_box.use_local_llm = self.use_local_llm
        initial_box.persister = self.persister

        if self.custom_prompt:
            initial_box.custom_prompt = self.custom_prompt
        if self.bootstrap_guided_prompt:
            initial_box.bootstrap_guided_prompt = self.bootstrap_guided_prompt
        if self.semantic_bridge_mode:
            initial_box.semantic_bridge_mode = self.semantic_bridge_mode
        if self.gemini_model:
            initial_box.gemini_model = self.gemini_model
        if self.gemini_api_key_env:
            initial_box.gemini_api_key_env = self.gemini_api_key_env
        if self.ollama_model:
            initial_box.ollama_model = self.ollama_model
        
        # Executar pipeline
        result_box = self.pipeline.run(initial_box)
        
        # Extrair estatísticas
        documents_processed = len(list(self.input_dir.glob("*.txt")))
        
        # Contar perguntas de competência do arquivo YAML
        competency_questions_count = 0
        if result_box.semantic_requirements_file:
            import yaml
            with open(result_box.semantic_requirements_file, 'r') as f:
                data = yaml.safe_load(f)
                competency_questions_count = len(data.get('competency_questions', []))
        
        # Coletar modelos Prolog gerados
        prolog_models = [str(f) for f in self.output_dir.glob("*_ontology.pl")]
        if not prolog_models:
            prolog_models = [str(f) for f in self.output_dir.glob("KOA_*.pl")]
        
        # Montar resultado
        return OnboardingResult(
            ontology_bootstrap_file=result_box.ontology_bootstrap_file or "",
            semantic_requirements_file=result_box.semantic_requirements_file or "",
            semantic_bridge_file=result_box.semantic_bridge_file or "",
            prolog_models=prolog_models,
            query_engine=result_box.artifacts.get('query_engine'),
            clarification_engine=result_box.artifacts.get('clarification_engine'),
            documents_processed=documents_processed,
            competency_questions_count=competency_questions_count
        )
    
    def run_partial(self, until_step: int) -> Box:
        """
        Executa parcialmente até determinada etapa.
        
        Args:
            until_step: Número da etapa (1-6)
                1: Onboarding inicial
                2: Bootstrap ontologia
                3: Onboarding guiado
                4: Unpacking semântico
                5: Ponte semântica
                6: Query engine
        
        Returns:
            Box com resultado parcial
        """
        if not 1 <= until_step <= 6:
            raise ValueError("until_step deve estar entre 1 e 6")
        
        # Criar Box inicial configurado
        initial_box = Box()
        initial_box.input_dir = str(self.input_dir)
        initial_box.output_dir = str(self.output_dir)
        initial_box.competency_questions_file = str(self.competency_questions_file)
        initial_box.domain = self.domain
        initial_box.language = self.language
        initial_box.use_local_llm = self.use_local_llm
        initial_box.persister = self.persister

        if self.custom_prompt:
            initial_box.custom_prompt = self.custom_prompt
        if self.bootstrap_guided_prompt:
            initial_box.bootstrap_guided_prompt = self.bootstrap_guided_prompt
        if self.semantic_bridge_mode:
            initial_box.semantic_bridge_mode = self.semantic_bridge_mode
        if self.gemini_model:
            initial_box.gemini_model = self.gemini_model
        if self.gemini_api_key_env:
            initial_box.gemini_api_key_env = self.gemini_api_key_env
        if self.ollama_model:
            initial_box.ollama_model = self.ollama_model
        
        # Executar apenas os jobs necessários
        partial_jobs = self.pipeline.jobs[:until_step]
        partial_pipeline = Pipeline(jobs=partial_jobs)
        
        return partial_pipeline.run(initial_box)


def create_pipeline(
    input_dir: str,
    output_dir: str,
    competency_questions_file: str,
    **kwargs
) -> CompleteOnboardingPipeline:
    """
    Função conveniente para criar pipeline completo.
    
    Args:
        input_dir: Diretório com documentos
        output_dir: Diretório de saída
        competency_questions_file: Arquivo com perguntas
        **kwargs: Parâmetros adicionais para CompleteOnboardingPipeline
    
    Returns:
        CompleteOnboardingPipeline configurado
    """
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
