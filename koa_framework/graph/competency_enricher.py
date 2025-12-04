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
    """Thin compatibility wrapper delegating to `CompetencyEnricher`.

    Provides the legacy methods `enrich_from_productions()` and
    `print_statistics()` by delegating execution to the actual implementation.
    """

    def __init__(self, engine=None, questions_path: Optional[str] = None, **kwargs):
        self.engine = engine
        self.questions_path = questions_path
        # Usa CompetencyEnricher diretamente para evitar recursão
        self._enricher = None  # Lazy initialization

    def _get_enricher(self):
        """Lazy initialization to avoid circular imports."""
        if self._enricher is None:
            self._enricher = CompetencyEnricher(
                engine=self.engine,
                questions_path=self.questions_path
            )
        return self._enricher

    def enrich_from_productions(self, limit: Optional[int] = None, batch_size: Optional[int] = None) -> Dict[str, Any]:
        return self._get_enricher().enrich_from_productions(limit=limit, batch_size=batch_size)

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


class CompetencyEnricher:
    """Alias for CompetencyGraphEnricher for backward compatibility."""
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
    
    def enrich_from_productions(
        self,
        limit: Optional[int] = None,
        batch_size: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Processa produções e gera relacionamentos baseados em competency questions.
        
        Args:
            limit: Limite de produções a processar (None = todas)
            batch_size: Número de produções por batch (None = usa config)
        
        Returns:
            Estatísticas do processamento
        """
        # Usa config se não especificado
        if batch_size is None:
            batch_size = KOAConfig.get_competency_batch_size()
        if limit is None:
            limit = KOAConfig.get_competency_limit()
        
        logger.info("🔍 Buscando produções no Neo4j...")
        
        # Busca produções com abstract
        productions = self._fetch_productions(limit)
        total = len(productions)
        
        if total == 0:
            logger.warning("Nenhuma produção encontrada")
            return {'productions_processed': 0, 'relations_created': 0}
        
        logger.info(f"📚 Encontradas {total} produções para processar")
        
        all_relations = []
        processed = 0
        
        # Processa em batches
        for i in range(0, total, batch_size):
            batch = productions[i:i + batch_size]
            logger.info(f"\n📦 Processando batch {i//batch_size + 1} ({len(batch)} produções)...")
            
            for prod in batch:
                try:
                    relations = self._analyze_production(prod)
                    all_relations.extend(relations)
                    processed += 1
                    
                    if relations:
                        logger.info(f"   ✅ {prod['titulo'][:50]}... → {len(relations)} relações")
                except Exception as e:
                    logger.error(f"   ❌ Erro ao processar {prod.get('titulo', 'N/A')}: {e}")
                    continue
        
        # Salva relacionamentos no Neo4j
        logger.info(f"\n💾 Salvando {len(all_relations)} relacionamentos no Neo4j...")
        saved = self._save_relations(all_relations)
        
        stats = {
            'productions_processed': processed,
            'relations_discovered': len(all_relations),
            'relations_created': saved,
            'competency_questions_used': len(self.questions)
        }
        
        logger.info("\n📊 Estatísticas:")
        logger.info(f"   • Produções processadas: {stats['productions_processed']}")
        logger.info(f"   • Relações descobertas: {stats['relations_discovered']}")
        logger.info(f"   • Relações criadas: {stats['relations_created']}")
        
        return stats
    
    def _fetch_productions(self, limit: Optional[int]) -> List[Dict]:
        """Busca produções do Neo4j."""
        query = """
        MATCH (prod:Producao)
        WHERE prod.abstract IS NOT NULL 
          AND prod.abstract <> '' 
          AND prod.abstract <> 'N/A'
          AND size(prod.abstract) > 100
        OPTIONAL MATCH (prof:Professor)-[:PRODUZIU]->(prod)
        WITH prod, collect({
            nome: prof.nome,
            lattes: prof.lattes
        }) as autores
        RETURN 
            prod.ontologyId as id,
            prod.titulo as titulo,
            prod.abstract as abstract,
            prod.tipo as tipo,
            prod.ano as ano,
            prod.area as area,
            autores
        ORDER BY prod.ano DESC
        """ + (f"LIMIT {limit}" if limit else "")
        
        result = self.engine.query(query)
        return [dict(r) for r in result]
    
    def _analyze_production(self, production: Dict) -> List[CompetencyRelation]:
        """
        Analisa uma produção usando competency questions e LLM.
        
        Args:
            production: Dicionário com dados da produção
        
        Returns:
            Lista de CompetencyRelation descobertos
        """
        llm = self._get_llm()
        
        # Monta contexto da produção
        titulo = production.get('titulo', '')
        abstract = production.get('abstract', '')
        autores = production.get('autores', [])
        area = production.get('area', '')
        
        # Monta prompt com competency questions
        questions_text = "\n".join([f"  {i+1}. {q}" for i, q in enumerate(self.questions)])
        autores_text = ", ".join([a['nome'] for a in autores if a.get('nome')])
        
        # Carrega prompts dos templates
        system_prompt = self._prompt_manager.get_prompt('competency_system')
        
        prompt = self._prompt_manager.get_prompt(
            'competency_analysis',
            titulo=titulo,
            autores_text=autores_text,
            area=area,
            abstract_preview=abstract[:500] if abstract else '',
            questions_text=questions_text
        )
        
        try:
            response = llm.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=KOAConfig.get_temperature(),
                max_tokens=KOAConfig.get_max_tokens()
            )
            
            # Parse resposta
            response = response.strip()
            if response.startswith("```"):
                response = response.split("```")[1]
                if response.startswith("json"):
                    response = response[4:]
                response = response.strip()
            
            data = json.loads(response)
            relations_data = data.get('relations', [])
            
            # Converte para CompetencyRelation
            relations = []
            for rel_data in relations_data:
                try:
                    relation = CompetencyRelation(
                        tipo=rel_data['tipo'],
                        origem=rel_data['origem'],
                        origem_tipo=rel_data['origem_tipo'],
                        destino=rel_data['destino'],
                        destino_tipo=rel_data['destino_tipo'],
                        explicacao=rel_data['explicacao'],
                        confianca=rel_data['confianca'],
                        competency_question_id=rel_data.get('competency_question_id', 'CQ_GERAL'),
                        metadata={
                            'producao_id': production['id'],
                            'producao_titulo': titulo,
                            'ano': production.get('ano')
                        }
                    )
                    relations.append(relation)
                except KeyError as e:
                    logger.debug(f"Relação inválida (falta campo {e}): {rel_data}")
                    continue
            
            return relations
        
        except json.JSONDecodeError as e:
            logger.error(f"Erro ao parsear JSON: {e}")
            logger.debug(f"Resposta: {response[:300]}...")
            return []
        except Exception as e:
            logger.error(f"Erro ao analisar produção: {e}")
            return []
    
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
                    r.producao_fonte = $producao_id,
                    r.created_at = datetime()
                RETURN r
                """
                
                result = self.engine.execute_write(query, {
                    'origem_nome': rel.origem,
                    'destino_nome': rel.destino,
                    'explicacao': rel.explicacao,
                    'confianca': rel.confianca,
                    'cq_id': rel.competency_question_id,
                    'producao_id': rel.metadata.get('producao_id')
                })
                
                if result and len(result) > 0:
                    saved += 1
            
            except Exception as e:
                logger.debug(f"Erro ao salvar relação {rel.origem} -> {rel.destino}: {e}")
                continue
        
        return saved
    
    def _ensure_node(self, nome: str, tipo: str):
        """Garante que nó existe (cria se não existir)."""
        # Para alguns tipos, o nó já deve existir (Professor, Producao)
        # Para outros (Conceito, Area, Problema), podemos criar
        if tipo in ['Conceito', 'Area', 'Problema', 'Domínio']:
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
