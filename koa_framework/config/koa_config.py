"""
Configurações do KOA Framework.

Centraliza todas as configurações e variáveis de ambiente.
Segue o princípio Single Responsibility do SOLID.
"""

import os
from typing import Optional


class KOAConfig:
    """Gerencia configurações do framework via variáveis de ambiente."""
    
    # ===== LLM Configuration =====
    
    @staticmethod
    def get_use_local_llm() -> bool:
        """Usa LLM local ao invés de API externa."""
        return os.getenv("KOA_USE_LOCAL_LLM", "true").lower() == "true"
    
    @staticmethod
    def get_use_ollama() -> bool:
        """Usa Ollama ao invés de HuggingFace."""
        return os.getenv("KOA_USE_OLLAMA", "true").lower() == "true"
    
    @staticmethod
    def get_ollama_model() -> str:
        """Nome do modelo Ollama."""
        return os.getenv("KOA_OLLAMA_MODEL", "qwen2.5:7b")
    
    @staticmethod
    def get_huggingface_model() -> str:
        """Nome do modelo HuggingFace."""
        return os.getenv("KOA_HUGGINGFACE_MODEL", "Qwen/Qwen2.5-3B-Instruct")
    
    @staticmethod
    def get_model_name() -> str:
        """Retorna nome do modelo baseado na configuração."""
        if KOAConfig.get_use_ollama():
            return KOAConfig.get_ollama_model()
        return KOAConfig.get_huggingface_model()
    
    @staticmethod
    def get_force_cpu() -> bool:
        """Força uso de CPU (apenas para HuggingFace)."""
        return os.getenv("KOA_FORCE_CPU", "false").lower() == "true"
    
    # ===== LLM Generation Parameters =====
    
    @staticmethod
    def get_temperature() -> float:
        """Temperatura para geração (0.0-1.0)."""
        return float(os.getenv("KOA_TEMPERATURE", "0.3"))
    
    @staticmethod
    def get_max_tokens() -> int:
        """Máximo de tokens para geração."""
        return int(os.getenv("KOA_MAX_TOKENS", "4000"))
    
    # ===== Semantic Discovery Configuration =====
    
    @staticmethod
    def get_semantic_min_relations() -> int:
        """Mínimo de relações a descobrir."""
        return int(os.getenv("KOA_SEMANTIC_MIN_RELATIONS", "5"))
    
    @staticmethod
    def get_semantic_ideal_relations() -> int:
        """Número ideal de relações a descobrir."""
        return int(os.getenv("KOA_SEMANTIC_IDEAL_RELATIONS", "15"))
    
    @staticmethod
    def get_semantic_min_confidence() -> float:
        """Confiança mínima para relações."""
        return float(os.getenv("KOA_SEMANTIC_MIN_CONFIDENCE", "0.7"))
    
    @staticmethod
    def get_semantic_max_confidence() -> float:
        """Confiança máxima para relações."""
        return float(os.getenv("KOA_SEMANTIC_MAX_CONFIDENCE", "0.95"))
    
    # ===== Competency Enrichment Configuration =====
    
    @staticmethod
    def get_competency_batch_size() -> int:
        """Tamanho do batch para competency enrichment."""
        return int(os.getenv("KOA_COMPETENCY_BATCH_SIZE", "1"))
    
    @staticmethod
    def get_competency_limit() -> Optional[int]:
        """Limite de produções para processar (None = todas)."""
        limit = int(os.getenv("KOA_COMPETENCY_LIMIT", "0"))
        return limit if limit > 0 else None
    
    @staticmethod
    def get_abstract_max_length() -> int:
        """Tamanho máximo do abstract no prompt."""
        return int(os.getenv("KOA_ABSTRACT_MAX_LENGTH", "500"))
    
    # ===== Neo4j Graph Configuration =====
    
    @staticmethod
    def get_neo4j_batch_size() -> int:
        """Tamanho do batch para construção de grafo."""
        return int(os.getenv("KOA_NEO4J_BATCH_SIZE", "30"))
    
    @staticmethod
    def get_neo4j_limit() -> Optional[int]:
        """Limite de documentos para processar (None = todos)."""
        limit = int(os.getenv("KOA_NEO4J_LIMIT", "0"))
        return limit if limit > 0 else None
    
    # ===== Paths Configuration =====
    
    @staticmethod
    def get_competency_questions_path() -> Optional[str]:
        """Caminho para arquivo de competency questions."""
        return os.getenv("KOA_COMPETENCY_QUESTIONS_PATH")
    
    @staticmethod
    def get_prompts_dir() -> Optional[str]:
        """Diretório customizado de prompts."""
        return os.getenv("KOA_PROMPTS_DIR")
    
    # ===== Feature Flags =====
    
    @staticmethod
    def get_enable_abstract_enrichment() -> bool:
        """Habilita enriquecimento de abstracts."""
        return os.getenv("KOA_ENABLE_ABSTRACT_ENRICHMENT", "true").lower() == "true"
    
    @staticmethod
    def get_enable_ontology_enrichment() -> bool:
        """Habilita enriquecimento ontológico."""
        return os.getenv("KOA_ENABLE_ONTOLOGY_ENRICHMENT", "true").lower() == "true"
    
    @staticmethod
    def get_enable_prolog_generation() -> bool:
        """Habilita geração de Prolog."""
        return os.getenv("KOA_ENABLE_PROLOG_GENERATION", "true").lower() == "true"
    
    @staticmethod
    def get_enable_neo4j_semantic_graph() -> bool:
        """Habilita construção de grafo semântico."""
        return os.getenv("KOA_ENABLE_NEO4J_SEMANTIC_GRAPH", "true").lower() == "true"
    
    @staticmethod
    def get_enable_competency_enrichment() -> bool:
        """Habilita competency enrichment."""
        return os.getenv("KOA_ENABLE_COMPETENCY_ENRICHMENT", 
                        os.getenv("ENABLE_COMPETENCY_ENRICHMENT", "true")).lower() == "true"
    
    @staticmethod
    def get_enable_semantic_enrichment() -> bool:
        """Habilita semantic enrichment."""
        return os.getenv("KOA_ENABLE_SEMANTIC_ENRICHMENT",
                        os.getenv("ENABLE_SEMANTIC_ENRICHMENT", "true")).lower() == "true"
    
    @staticmethod
    def get_enable_neo4j_graph() -> bool:
        """Habilita criação do grafo Neo4j."""
        return os.getenv("KOA_ENABLE_NEO4J_GRAPH",
                        os.getenv("ENABLE_NEO4J_GRAPH", "true")).lower() == "true"
    
    @staticmethod
    def get_enable_concept_extraction() -> bool:
        """Habilita extração de conceitos."""
        return os.getenv("KOA_ENABLE_CONCEPT_EXTRACTION",
                        os.getenv("ENABLE_CONCEPT_EXTRACTION", "true")).lower() == "true"

    @staticmethod
    def get_enable_neo4j_enrichment() -> bool:
        """Habilita o fluxo unificado de enriquecimento Neo4j.

        Mantém compatibilidade com flags antigas relacionadas ao Neo4j.
        """
        # Nova variável preferencial
        if os.getenv("KOA_ENABLE_NEO4J_ENRICHMENT") is not None:
            return os.getenv("KOA_ENABLE_NEO4J_ENRICHMENT", "false").lower() == "true"

        return False

    @staticmethod
    def get_enable_prolog_enrichment() -> bool:
        """Habilita o fluxo unificado de enriquecimento Prolog.

        Mantém compatibilidade com flags antigas relacionadas ao Prolog/ontologia.
        """
        if os.getenv("KOA_ENABLE_PROLOG_ENRICHMENT") is not None:
            return os.getenv("KOA_ENABLE_PROLOG_ENRICHMENT", "false").lower() == "true"

        return False
    
    # ===== Domain Configuration =====
    
    @staticmethod
    def get_node_label() -> str:
        """Main node label (ex: Document, Contract, Production)."""
        return os.getenv("KOA_NODE_LABEL", "Document")
    
    @staticmethod
    def get_relation_type() -> str:
        """Main relationship type (ex: MENTIONS, CONTAINS)."""
        return os.getenv("KOA_RELATION_TYPE", "MENTIONS")
    
    @staticmethod
    def get_domain_description() -> str:
        """Descrição do domínio para prompts (ex: 'contracts and ontologies', 'academic productions')."""
        return os.getenv("KOA_DOMAIN_DESCRIPTION", "knowledge graphs and documents")
    
    @staticmethod
    def get_entity_examples() -> str:
        """Exemplos de entidades para prompts (ex: 'contract, party', 'article, author')."""
        return os.getenv("KOA_ENTITY_EXAMPLES", "document, entity, concept, domain")
    
    @staticmethod
    def get_entity_examples() -> str:
        """Exemplos de entidades para prompts (ex: 'contract, party', 'article, author')."""
        return os.getenv("KOA_ENTITY_EXAMPLES", "article, author, concept, area")
