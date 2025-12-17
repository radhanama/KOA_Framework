#!/usr/bin/env python3
"""
Base Semantic Enricher (Generic Framework Component)
=====================================================

Generic base class for semantic enrichment using LLM + Neo4j + Prolog.
Domain-specific implementations should extend this class.
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod
import json
import re


@dataclass
class SemanticRelation:
    """Representa uma relação semântica extraída"""
    source: str
    relation: str
    target: str
    confidence: float
    evidence: Optional[str] = None
    explanation: Optional[str] = None
    article_id: Optional[str] = None


class BaseSemanticEnricher(ABC):
    """
    Base class for semantic enrichment pipelines.
    
    Provides generic LLM extraction and Neo4j persistence.
    Domain-specific implementations should:
    - Implement fetch_documents_for_enrichment()
    - Implement create_concepts_if_needed()
    - Optionally override extract_relations_with_llm()
    - Optionally override persist_relations_to_neo4j()
    """
    
    def __init__(self, neo4j_driver, llm_model: str = "qwen2.5:3b", prompt_template: Optional[str] = None):
        self.driver = neo4j_driver
        self.llm_model = llm_model
        self.prompt_template = prompt_template or self._get_default_prompt()
        
        # Verificar se Ollama está disponível
        try:
            import ollama
            ollama.list()
            self.ollama_available = True
            print(f"✓ Ollama conectado - Modelo: {self.llm_model}")
        except Exception as e:
            self.ollama_available = False
            print(f"⚠️  Ollama não disponível: {e}")
    
    def _get_default_prompt(self) -> str:
        """Retorna prompt padrão para extração de relações"""
        return """
Analise o texto e identifique relações ESPECÍFICAS entre conceitos.

❌ PROIBIDO usar: RELACIONA_COM, MENCIONA, CITA, ASSOCIA, CONECTA, VINCULA, ABORDA, TRATA

✅ Use apenas relações ESPECÍFICAS com semântica clara e verificável no texto.

Retorne JSON com array 'relations':
[
  {
    "source": "Conceito Origem",
    "relation": "VERBO_ACAO_ESPECIFICO",
    "target": "Conceito Destino",
    "confidence": 0.85,
    "evidence": "Trecho que comprova",
    "explanation": "Por que essa relação existe"
  }
]
"""
    
    @abstractmethod
    def fetch_documents_for_enrichment(self, limit: Optional[int] = None) -> List[Dict]:
        """
        Busca documentos para enriquecimento.
        Deve retornar lista de dicts com: id, title, text, metadata
        """
        pass
    
    @abstractmethod
    def create_concepts_if_needed(self, concept_name: str, session) -> str:
        """
        Cria conceito no Neo4j se não existir.
        Retorna o ID/nome do conceito.
        """
        pass
    
    def extract_relations_with_llm(self, text: str, context: Dict[str, Any]) -> List[SemanticRelation]:
        """
        Extrai relações usando LLM.
        Pode ser sobrescrito para customização.
        """
        if not self.ollama_available:
            return []
        
        try:
            import ollama
            
            # Construir prompt
            prompt = f"{self.prompt_template}\n\n**TEXTO:**\n{text[:2000]}"
            
            # Chamar LLM
            response = ollama.generate(model=self.llm_model, prompt=prompt)
            response_text = response.get('response', '')
            
            # Extrair JSON
            relations = self._parse_llm_response(response_text, context)
            return relations
        
        except Exception as e:
            print(f"⚠️  Erro na extração LLM: {e}")
            return []
    
    def _parse_llm_response(self, response_text: str, context: Dict) -> List[SemanticRelation]:
        """Parse da resposta LLM para extrair relações"""
        try:
            # Tentar extrair JSON do texto
            json_match = re.search(r'\[[\s\S]*\]', response_text)
            if json_match:
                data = json.loads(json_match.group(0))
            else:
                # Tentar como objeto JSON com chave 'relations'
                obj_match = re.search(r'\{[\s\S]*\}', response_text)
                if obj_match:
                    obj = json.loads(obj_match.group(0))
                    data = obj.get('relations', [])
                else:
                    return []
            
            relations = []
            for r in data:
                if not isinstance(r, dict):
                    continue
                
                # Filtrar relações genéricas
                rel_type = r.get('relation', '').upper()
                generic_types = ['RELACIONA_COM', 'MENCIONA', 'CITA', 'ASSOCIA', 
                                'CONECTA', 'VINCULA', 'ABORDA', 'TRATA']
                if rel_type in generic_types:
                    continue
                
                relations.append(SemanticRelation(
                    source=r.get('source', ''),
                    relation=rel_type,
                    target=r.get('target', ''),
                    confidence=float(r.get('confidence', 0.7)),
                    evidence=r.get('evidence'),
                    explanation=r.get('explanation'),
                    article_id=context.get('id')
                ))
            
            return relations
        
        except Exception as e:
            print(f"⚠️  Erro ao parsear resposta LLM: {e}")
            return []
    
    def persist_relations_to_neo4j(self, relations: List[SemanticRelation], session) -> int:
        """
        Persiste relações no Neo4j.
        Pode ser sobrescrito para customização.
        """
        count = 0
        for rel in relations:
            try:
                # Criar conceitos se necessário
                self.create_concepts_if_needed(rel.source, session)
                self.create_concepts_if_needed(rel.target, session)
                
                # Criar relação
                query = f"""
                MATCH (c1:Conceito {{nome: $source}})
                MATCH (c2:Conceito {{nome: $target}})
                MERGE (c1)-[r:{rel.relation}]->(c2)
                SET r.confianca = $confidence,
                    r.source = 'llm',
                    r.evidencia = $evidence,
                    r.explicacao = $explanation,
                    r.artigo_origem = $article_id,
                    r.created_at = datetime()
                RETURN r
                """
                
                session.run(query,
                    source=rel.source,
                    target=rel.target,
                    confidence=rel.confidence,
                    evidence=rel.evidence,
                    explanation=rel.explanation,
                    article_id=rel.article_id
                )
                count += 1
            
            except Exception as e:
                print(f"⚠️  Erro ao persistir relação: {e}")
        
        return count
    
    def run_enrichment(self, limit: Optional[int] = None, batch_size: int = 10) -> Dict[str, int]:
        """
        Executa pipeline completo de enrichment.
        """
        print("\n" + "="*80)
        print("  🚀 INICIANDO SEMANTIC ENRICHMENT")
        print("="*80 + "\n")
        
        # 1. Buscar documentos
        documents = self.fetch_documents_for_enrichment(limit)
        print(f"📚 {len(documents)} documentos para processar\n")
        
        stats = {
            'documents_processed': 0,
            'relations_extracted': 0,
            'relations_persisted': 0
        }
        
        # 2. Processar em batches
        with self.driver.session() as session:
            for i, doc in enumerate(documents, 1):
                print(f"[{i}/{len(documents)}] Processando: {doc.get('title', doc.get('id'))[:60]}...")
                
                # Extrair relações
                relations = self.extract_relations_with_llm(
                    doc.get('text', ''),
                    {'id': doc.get('id'), 'title': doc.get('title')}
                )
                
                stats['documents_processed'] += 1
                stats['relations_extracted'] += len(relations)
                
                # Persistir
                if relations:
                    persisted = self.persist_relations_to_neo4j(relations, session)
                    stats['relations_persisted'] += persisted
                    print(f"  ✓ {persisted} relações persistidas")
        
        print("\n" + "="*80)
        print("  ✅ ENRICHMENT CONCLUÍDO")
        print("="*80)
        print(f"\n📊 Estatísticas:")
        print(f"   Documentos processados: {stats['documents_processed']}")
        print(f"   Relações extraídas: {stats['relations_extracted']}")
        print(f"   Relações persistidas: {stats['relations_persisted']}")
        print()
        
        return stats
