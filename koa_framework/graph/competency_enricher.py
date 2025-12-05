"""Compatibility wrapper for legacy `CompetencyGraphEnricher`.

This module previously contained a full implementation. To centralize the
logic we delegate to `UnifiedEnricher`. This file preserves the public API
(`CompetencyGraphEnricher`) so older importers keep working.
"""

from typing import Optional, Dict, Any, List
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from .unified_enricher import UnifiedEnricher
from koa_framework.config import KOAConfig
from koa_framework.prompts import PromptManager

# Logger local
logger = logging.getLogger(__name__)


@dataclass
class CompetencyRelation:
    tipo: str
    origem: str
    origem_tipo: str
    destino: str
    destino_tipo: str
    explicacao: str
    confianca: float
    competency_question_id: str
    metadata: Dict[str, Any]


class CompetencyGraphEnricher:
    """Thin compatibility wrapper delegating to a competency enricher.

    Provides the legacy methods `enrich_from_productions()` and
    `print_statistics()` by delegating execution to the actual implementation.
    
    For academic domain, pass AcademicCompetencyEnricher as enricher_class.
    """

    def __init__(self, engine=None, questions_path: Optional[str] = None, enricher_class=None, **kwargs):
        self.engine = engine
        self.questions_path = questions_path
        self.enricher_class = enricher_class
        # Usa enricher_class fornecido ou BaseCompetencyEnricher como fallback
        self._enricher = None  # Lazy initialization

    def _get_enricher(self):
        """Lazy initialization to avoid circular imports."""
        if self._enricher is None:
            if self.enricher_class:
                # Use provided enricher class (e.g., AcademicCompetencyEnricher)
                self._enricher = self.enricher_class(
                    engine=self.engine,
                    questions_path=self.questions_path
                )
            else:
                # Default to BaseCompetencyEnricher (will fail if abstract methods not implemented)
                import warnings
                warnings.warn(
                    "CompetencyGraphEnricher initialized without enricher_class. "
                    "For academic domain, pass AcademicCompetencyEnricher. "
                    "Using BaseCompetencyEnricher which requires abstract method implementation.",
                    UserWarning
                )
                self._enricher = BaseCompetencyEnricher(
                    engine=self.engine,
                    questions_path=self.questions_path
                )
        return self._enricher

    def enrich_from_productions(self, limit: Optional[int] = None, batch_size: Optional[int] = None) -> Dict[str, Any]:
        return self._get_enricher().enrich_from_nodes(limit=limit, batch_size=batch_size)

    def print_statistics(self):
        try:
            enricher = self._get_enricher()
            if hasattr(enricher, 'print_statistics'):
                enricher.print_statistics()
        except Exception:
            pass

    def generate_bridge(self, semantic_requirements_file: str, ontology_bootstrap_file: str) -> str:
        """
        Generate a semantic bridge ontology that connects competency questions to domain ontology.
        
        This method creates an OWL/Turtle ontology that maps high-level concepts from 
        competency questions to low-level predicates in the domain ontology.
        
        Args:
            semantic_requirements_file: Path to YAML file with competency questions
            ontology_bootstrap_file: Path to TTL file with domain ontology
        
        Returns:
            TTL (Turtle) content for the semantic bridge ontology
        """
        import yaml
        
        # Load semantic requirements
        with open(semantic_requirements_file, 'r', encoding='utf-8') as f:
            requirements = yaml.safe_load(f)
        
        # Load bootstrap ontology
        with open(ontology_bootstrap_file, 'r', encoding='utf-8') as f:
            bootstrap_ttl = f.read()
        
        # Extract predicates from bootstrap ontology
        predicates = self._extract_predicates_from_ttl(bootstrap_ttl)
        
        # Generate bridge using LLM
        questions = requirements.get('competency_questions', [])
        bridge_content = self._generate_bridge_with_llm(questions, predicates, bootstrap_ttl)
        
        return bridge_content
    
    def _extract_predicates_from_ttl(self, ttl_content: str) -> list:
        """Extract predicate names from TTL ontology."""
        import re
        predicates = []
        # Simple extraction - look for definitions like ":predicate_name rdf:type"
        pattern = r':(\w+)\s+rdf:type\s+(owl:\w+)'
        matches = re.findall(pattern, ttl_content)
        for match in matches:
            predicates.append(match[0])
        return predicates
    
    def _generate_bridge_with_llm(self, questions: list, predicates: list, bootstrap_ttl: str) -> str:
        """Use LLM to generate semantic bridge ontology."""
        from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
        
        llm = LocalLLMAdapter()
        
        system_prompt = """You are an ontology engineer specializing in creating semantic bridges.
Create an OWL/Turtle ontology that maps competency questions to domain predicates."""
        
        prompt = f"""Create a semantic bridge ontology that connects these competency questions to the domain predicates.

Competency Questions:
{chr(10).join(f'- {q}' for q in questions)}

Available Domain Predicates:
{chr(10).join(f'- {p}' for p in predicates)}

Bootstrap Ontology (for reference):
{bootstrap_ttl[:1000]}...

Generate an OWL/Turtle file that defines:
1. High-level concepts from the questions
2. Mappings between question concepts and domain predicates
3. SPARQL query patterns for answering the questions

Output only the Turtle/TTL content:"""
        
        return llm.generate(prompt, system_prompt=system_prompt, max_tokens=3000)


class BaseCompetencyEnricher:
    """Base class for Competency Enrichers.
    
    Provides the skeleton for fetching nodes and analyzing them with LLM.
    Subclasses must implement _fetch_nodes and _analyze_node.
    """
    def __init__(
        self,
        engine,  # Neo4jEngine
        questions_path: Optional[str] = None,
        model_name: Optional[str] = None,
        force_cpu: Optional[bool] = None,
        use_ollama: Optional[bool] = None
    ):
        """
        Inicializa enricher.
        
        Args:
            engine: Instância de Neo4jEngine
            questions_path: Caminho para arquivo de competency questions
                           (usa KOA_COMPETENCY_QUESTIONS_PATH se None)
            model_name: Modelo LLM (usa config se None)
            force_cpu: Força uso de CPU (usa config se None)
            use_ollama: Usa Ollama ao invés de HuggingFace (usa config se None)
        """
        self.engine = engine
        
        # Usa configuração se não especificado
        if questions_path is None:
            questions_path = KOAConfig.get_competency_questions_path()
        self.questions = self._load_questions(questions_path) if questions_path else []
        
        self.model_name = model_name if model_name is not None else KOAConfig.get_model_name()
        self.force_cpu = force_cpu if force_cpu is not None else KOAConfig.get_force_cpu()
        self.use_ollama = use_ollama if use_ollama is not None else KOAConfig.get_use_ollama()
        
        self._llm = None
        self._prompt_manager = PromptManager()
        
        # Carrega config de prompts
        prompts_dir = KOAConfig.get_prompts_dir()
        if prompts_dir:
            self._prompt_manager = PromptManager(Path(prompts_dir))
    
    def _load_questions(self, path: str) -> List[str]:
        """Carrega competency questions de arquivo."""
        questions = []
        file_path = Path(path)
        
        if not file_path.exists():
            logger.warning(f"Arquivo de competency questions não encontrado: {path}")
            return []
        
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # Ignora linhas vazias e comentários
                if line and not line.startswith('#'):
                    questions.append(line)
        
        logger.info(f"✅ Carregadas {len(questions)} competency questions")
        return questions
    
    def _get_llm(self):
        """Inicializa LLM local lazy (apenas quando necessário)."""
        if self._llm is None:
            from koa_framework.onboarding.local_llm_adapter import LocalLLMAdapter
            logger.info(f"🤖 Inicializando LLM local: {self.model_name}")
            if self.use_ollama:
                logger.info("  🎮 Usando Ollama (GPU)")
            else:
                logger.info(f"  🖥️  Usando HuggingFace (CPU: {self.force_cpu})")
            self._llm = LocalLLMAdapter(
                model_name=self.model_name,
                force_cpu=self.force_cpu,
                use_ollama=self.use_ollama
            )
            logger.info("✅ LLM local carregado")
        return self._llm
    
    def enrich_from_nodes(
        self,
        limit: Optional[int] = None,
        batch_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Processa nós e gera relacionamentos baseados em competency questions.
        
        Args:
            limit: Limite de nós a processar (None = todas)
            batch_size: Número de nós por batch (None = usa config)
        
        Returns:
            Estatísticas do processamento
        """
        # Usa config se não especificado
        if batch_size is None:
            batch_size = KOAConfig.get_competency_batch_size()
        if limit is None:
            limit = KOAConfig.get_competency_limit()
        
        logger.info("🔍 Buscando nós no Neo4j...")
        
        # Busca nós
        nodes = self._fetch_nodes(limit)
        total = len(nodes)
        
        if total == 0:
            logger.warning("Nenhum nó encontrado")
            return {'nodes_processed': 0, 'relations_created': 0}
        
        logger.info(f"📚 Encontrados {total} nós para processar")
        
        all_relations = []
        processed = 0
        
        # Processa em batches
        for i in range(0, total, batch_size):
            batch = nodes[i:i + batch_size]
            logger.info(f"\n📦 Processando batch {i//batch_size + 1} ({len(batch)} nós)...")
            
            for node in batch:
                try:
                    relations = self._analyze_node(node)
                    all_relations.extend(relations)
                    processed += 1
                    
                    if relations:
                        # Use generic label for logging (first non-empty value)
                        label = node.get('id') or node.get('name') or 'Node'
                        logger.info(f"   ✅ {str(label)[:50]}... → {len(relations)} relações")
                except Exception as e:
                    logger.error(f"   ❌ Erro ao processar {node.get('id', 'N/A')}: {e}")
                    continue
        
        # Salva relacionamentos no Neo4j
        logger.info(f"\n💾 Salvando {len(all_relations)} relacionamentos no Neo4j...")
        saved = self._save_relations(all_relations)
        
        stats = {
            'nodes_processed': processed,
            'relations_discovered': len(all_relations),
            'relations_created': saved,
            'competency_questions_used': len(self.questions)
        }
        
        logger.info("\n📊 Estatísticas:")
        logger.info(f"   • Nós processados: {stats['nodes_processed']}")
        logger.info(f"   • Relações descobertas: {stats['relations_discovered']}")
        logger.info(f"   • Relações criadas: {stats['relations_created']}")
        
        return stats
    
    def _fetch_nodes(self, limit: Optional[int]) -> List[Dict]:
        """Busca nós do Neo4j. Deve ser implementado pela subclasse."""
        raise NotImplementedError("Subclasses devem implementar _fetch_nodes")
    
    def _analyze_node(self, node: Dict) -> List[CompetencyRelation]:
        """
        Analisa um nó usando competency questions e LLM.
        Deve ser implementado pela subclasse.
        """
        raise NotImplementedError("Subclasses devem implementar _analyze_node")
    
    def _save_relations(self, relations: List[CompetencyRelation]) -> int:
        """
        Salva relacionamentos no Neo4j.
        
        Args:
            relations: Lista de CompetencyRelation
        
        Returns:
            Número de relacionamentos salvos
        """
        saved = 0
        
        for rel in relations:
            try:
                # Cria/atualiza nós se não existirem
                self._ensure_node(rel.origem, rel.origem_tipo)
                self._ensure_node(rel.destino, rel.destino_tipo)
                
                # Cria relacionamento
                query = f"""
                MATCH (origem:{rel.origem_tipo} {{nome: $origem_nome}})
                MATCH (destino:{rel.destino_tipo} {{nome: $destino_nome}})
                MERGE (origem)-[r:{rel.tipo}]->(destino)
                SET r.source = 'competency_question',
                    r.explicacao = $explicacao,
                    r.confianca = $confianca,
                    r.competency_question_id = $cq_id,
                    r.source_node_id = $source_id,
                    r.created_at = datetime()
                RETURN r
                """
                
                result = self.engine.execute_write(query, {
                    'origem_nome': rel.origem,
                    'destino_nome': rel.destino,
                    'explicacao': rel.explicacao,
                    'confianca': rel.confianca,
                    'cq_id': rel.competency_question_id,
                    'source_id': rel.metadata.get('source_node_id') or rel.metadata.get('producao_id')  # backward compat
                })
                
                if result and len(result) > 0:
                    saved += 1
            
            except Exception as e:
                logger.debug(f"Erro ao salvar relação {rel.origem} -> {rel.destino}: {e}")
                continue
        
        return saved
    
    def _ensure_node(self, nome: str, tipo: str):
        """Garante que nó existe (cria se não existir)."""
        # Some types should already exist (main domain nodes)
        # Others (Conceito, Area, Problema, Domínio) can be created on-the-fly
        creatable_types = ['Conceito', 'Area', 'Problema', 'Domínio', 'Topic', 'Category']
        if tipo in creatable_types:
            query = f"""
            MERGE (n:{tipo} {{nome: $nome}})
            ON CREATE SET n.id = $id, n.created_by = 'competency_enricher'
            RETURN n
            """
            
            # Gera ID a partir do nome (normalizado)
            node_id = nome.lower().replace(' ', '_').replace('-', '_')
            
            self.engine.execute_write(query, {
                'nome': nome,
                'id': node_id
            })
    
    def get_statistics(self) -> Dict[str, Any]:
        """Retorna estatísticas dos relacionamentos de competency questions."""
        query = """
        MATCH ()-[r]->()
        WHERE r.source = 'competency_question'
        RETURN 
            type(r) as tipo,
            count(*) as total,
            avg(r.confianca) as confianca_media,
            collect(DISTINCT r.competency_question_id)[0..5] as sample_cqs
        ORDER BY total DESC
        """
        
        result = self.engine.query(query)
        
        stats = {
            'total_relations': 0,
            'by_type': []
        }
        
        for record in result:
            stats['by_type'].append(dict(record))
            stats['total_relations'] += record['total']
        
        return stats
    
    def print_statistics(self):
        """Imprime estatísticas formatadas."""
        stats = self.get_statistics()
        
        print("\n" + "=" * 70)
        print("📊 ESTATÍSTICAS - COMPETENCY QUESTION ENRICHMENT")
        print("=" * 70)
        print(f"\nTotal de relacionamentos: {stats['total_relations']}")
        print("\n🔗 Por tipo de relacionamento:")
        
        for rel_type in stats['by_type']:
            conf = rel_type['confianca_media']
            print(f"  • {rel_type['tipo']}: {rel_type['total']} "
                  f"(confiança média: {conf:.2f})")
        
        print("=" * 70)
