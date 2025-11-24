"""
Competency-based Graph Enrichment usando LLM Local.

Este módulo implementa a mesma funcionalidade que o CompetencyBasedEnricher
faz para Prolog, mas para Neo4j usando LLM local.

Lê competency questions e usa LLM para inferir relacionamentos semânticos
que respondem a essas questões, salvando diretamente no Neo4j.
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CompetencyRelation:
    """Relacionamento inferido a partir de competency question."""
    tipo: str
    origem: str
    origem_tipo: str  # Professor, Conceito, Producao, etc
    destino: str
    destino_tipo: str
    explicacao: str
    confianca: float
    competency_question_id: str
    metadata: Dict[str, Any]


class CompetencyGraphEnricher:
    """
    Enriquece grafo Neo4j baseado em Competency Questions usando LLM local.
    
    Similar ao CompetencyBasedEnricher do módulo Prolog, mas:
    - Usa Neo4j ao invés de Prolog
    - Usa LLM local ao invés de Gemini
    - Gera relacionamentos semânticos diretamente no grafo
    
    Example:
        ```python
        from koa_framework.graph import Neo4jEngine, CompetencyGraphEnricher
        
        engine = Neo4jEngine()
        enricher = CompetencyGraphEnricher(
            engine=engine,
            questions_path="competency_questions.txt",
            model_name="Qwen/Qwen2.5-3B-Instruct"
        )
        
        # Processa produções e gera relacionamentos
        stats = enricher.enrich_from_productions(limit=100)
        print(f"Criados {stats['relations_created']} relacionamentos")
        ```
    """
    
    def __init__(
        self,
        engine,  # Neo4jEngine
        questions_path: Optional[str] = None,
        model_name: str = "Qwen/Qwen2.5-3B-Instruct",
        force_cpu: bool = True
    ):
        """
        Inicializa enricher.
        
        Args:
            engine: Instância de Neo4jEngine
            questions_path: Caminho para arquivo de competency questions
            model_name: Modelo LLM local a usar
            force_cpu: Força uso de CPU
        """
        self.engine = engine
        self.questions = self._load_questions(questions_path) if questions_path else []
        self.model_name = model_name
        self.force_cpu = force_cpu
        self._llm = None
    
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
            self._llm = LocalLLMAdapter(
                model_name=self.model_name,
                force_cpu=self.force_cpu
            )
            logger.info("✅ LLM local carregado")
        return self._llm
    
    def enrich_from_productions(
        self,
        limit: Optional[int] = None,
        batch_size: int = 10
    ) -> Dict[str, Any]:
        """
        Processa produções e gera relacionamentos baseados em competency questions.
        
        Args:
            limit: Limite de produções a processar (None = todas)
            batch_size: Número de produções por batch
        
        Returns:
            Estatísticas do processamento
        """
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
        
        system_prompt = """Você é um especialista em análise semântica de artigos acadêmicos.
Sua tarefa é identificar relacionamentos semânticos que respondem às competency questions fornecidas."""
        
        prompt = f"""Analise este artigo científico e identifique relacionamentos semânticos que respondam às competency questions.

ARTIGO:
Título: {titulo}
Autores: {autores_text}
Área: {area}
Abstract: {abstract[:500]}...

COMPETENCY QUESTIONS:
{questions_text}

Identifique relacionamentos que ajudem a responder estas questões, como:

1. **Expertise**: Autor DOMINA conceito, Autor ESPECIALISTA_EM área
2. **Colaboração**: Autor1 COLABORA_COM Autor2 (se coautores)
3. **Conceitos**: Conceito1 RELACIONADO_A Conceito2, Conceito APLICA tecnologia
4. **Hierarquia**: Conceito_específico É_TIPO_DE Conceito_geral
5. **Temporal**: Tecnologia_nova EVOLUI_DE Tecnologia_antiga
6. **Domínio**: Conceito PERTENCE_A_DOMÍNIO área
7. **Problema**: Conceito RESOLVE problema

FORMATO DE SAÍDA (JSON válido):
{{
  "relations": [
    {{
      "tipo": "TIPO_RELACAO",
      "origem": "nome_origem",
      "origem_tipo": "Professor|Conceito|Area",
      "destino": "nome_destino",
      "destino_tipo": "Professor|Conceito|Area|Problema",
      "explicacao": "Explicação clara (1 linha)",
      "confianca": 0.85,
      "competency_question_id": "CQ01|CQ02|..."
    }}
  ]
}}

IMPORTANTE:
- Foque em relacionamentos que respondem às competency questions
- Use tipos de relação específicos e descritivos
- Confiança baseada na clareza da evidência (0.7-0.95)
- Identifique 5-15 relacionamentos relevantes
- origem_tipo e destino_tipo devem ser: Professor, Conceito, Area, Problema, ou Domínio

JSON:"""
        
        try:
            response = llm.generate(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3,
                max_tokens=3000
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
