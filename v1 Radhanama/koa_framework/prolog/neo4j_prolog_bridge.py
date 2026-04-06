#!/usr/bin/env python3
"""
Neo4j-Prolog Bridge (Generic Framework Component)
==================================================

Generic bridge between Neo4j and Prolog for hybrid architectures.
Domain-specific implementations should extend this base class.
"""

import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict

try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except Exception:  # optional infrastructure dependency
    GraphDatabase = None  # type: ignore[assignment,misc]
    NEO4J_AVAILABLE = False

# Pyswip é opcional - apenas para queries interativas
try:
    from pyswip import Prolog
    PYSWIP_AVAILABLE = True
except Exception:  # ImportError (no pyswip) or SwiPrologNotFoundError (no native binary)
    PYSWIP_AVAILABLE = False


@dataclass
class PrologFact:
    """Representa um fato Prolog gerado do Neo4j"""
    predicate: str  # Nome do predicado (ex: 'utiliza')
    args: List[str]  # Argumentos (ex: ['artigo_123', 'machine_learning'])
    domain: str  # Domínio (ex: 'tecnologia')
    metadata: Dict[str, Any]  # Metadados (confidence, explanation, etc.)
    
    def to_prolog_string(self) -> str:
        """Converte para string Prolog"""
        args_str = ', '.join(f"'{arg}'" if isinstance(arg, str) else str(arg) for arg in self.args)
        return f"{self.predicate}({args_str})."
    
    def to_prolog_with_metadata(self) -> str:
        """Converte para string Prolog com metadados"""
        args_str = ', '.join(f"'{arg}'" if isinstance(arg, str) else str(arg) for arg in self.args)
        conf = self.metadata.get('confianca', 0.0)
        return f"{self.predicate}({args_str}, {conf})."


class BaseDomainMapper:
    """Base class for domain mappers - should be extended with domain-specific logic"""
    
    @classmethod
    def classify_concept(cls, concept_name: str) -> str:
        """
        Classifica conceito em um domínio.
        Deve ser sobrescrito por implementações específicas.
        """
        raise NotImplementedError("Subclasses must implement classify_concept()")


class BaseNeo4jPrologBridge:
    """
    Generic bridge between Neo4j and Prolog.
    
    Provides base functionality for:
    1. Extracting facts from Neo4j
    2. Generating Prolog files by domain
    3. Executing Prolog queries
    4. Managing cross-domain queries
    
    Domain-specific implementations should:
    - Provide domain_mapper_class
    - Override extraction methods if needed
    """
    
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str, 
                 prolog_base_path: str = "./prolog_kb", domain_mapper_class=None):
        self.neo4j_driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
        self.prolog_base_path = Path(prolog_base_path)
        self.prolog = None
        self.domain_mapper = domain_mapper_class or BaseDomainMapper
        
        if PYSWIP_AVAILABLE:
            self.prolog = Prolog()
            # Carregar core Prolog se existir
            core_path = self.prolog_base_path / "core.pl"
            if core_path.exists():
                self.prolog.consult(str(core_path))
    
    def extract_relations_by_type(self, relation_types: List[str], limit: Optional[int] = None) -> List[Dict]:
        """
        Generic method to extract relations from Neo4j.
        Can be used by domain-specific implementations.
        """
        results = []
        with self.neo4j_driver.session() as session:
            for rel_type in relation_types:
                query = f"""
                MATCH (c1:Conceito)-[r:{rel_type}]->(c2:Conceito)
                RETURN 
                    c1.nome as conceito_origem,
                    c2.nome as conceito_destino,
                    r.confianca as confianca,
                    r.explicacao as explicacao,
                    r.source as source,
                    type(r) as tipo
                {f'LIMIT {limit}' if limit else ''}
                """
                
                try:
                    result = session.run(query)
                    for record in result:
                        results.append(dict(record))
                except Exception as e:
                    print(f"⚠️  Erro ao extrair relação {rel_type}: {e}")
        
        return results
    
    def generate_prolog_files_by_domain(self, facts_by_domain: Dict[str, List[PrologFact]]):
        """
        Generic method to generate Prolog files organized by domain.
        """
        self.prolog_base_path.mkdir(parents=True, exist_ok=True)
        
        for domain, facts in facts_by_domain.items():
            if not facts:
                continue
            
            domain_file = self.prolog_base_path / f"{domain}.pl"
            
            with open(domain_file, 'w', encoding='utf-8') as f:
                f.write(f"% Domínio: {domain}\n")
                f.write(f"% Gerado automaticamente do Neo4j\n")
                f.write(f"% Total de fatos: {len(facts)}\n\n")
                
                for fact in facts:
                    f.write(fact.to_prolog_with_metadata() + '\n')
            
            print(f"✓ Gerado: {domain_file} ({len(facts)} fatos)")
    
    def query_prolog(self, query_str: str, domain: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Generic method to execute Prolog queries.
        """
        if not PYSWIP_AVAILABLE or not self.prolog:
            print("⚠️  Prolog não disponível")
            return []
        
        # Carregar domínio específico se solicitado
        if domain:
            domain_file = self.prolog_base_path / f"{domain}.pl"
            if domain_file.exists():
                try:
                    self.prolog.consult(str(domain_file))
                except Exception as e:
                    print(f"⚠️  Erro ao consultar {domain_file}: {e}")
        
        try:
            results = list(self.prolog.query(query_str))
            return results
        except Exception as e:
            print(f"⚠️  Erro na query Prolog: {e}")
            return []
    
    def close(self):
        """Fecha conexão com Neo4j"""
        if self.neo4j_driver:
            self.neo4j_driver.close()
    
    def __del__(self):
        self.close()
