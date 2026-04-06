"""
Neo4j Engine - Motor de execução para graph databases.

Similar ao PrologEngine, mas para Neo4j. Permite queries Cypher,
criação de nodes/relationships e estatísticas.
"""

from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass
from neo4j import GraphDatabase, Driver, Session
import os
import logging

from .graph_engine import GraphEngine

logger = logging.getLogger(__name__)


@dataclass
class GraphQueryResult:
    """Resultado de uma query Cypher."""
    records: List[Dict[str, Any]]
    summary: Optional[Dict[str, Any]] = None
    
    def __len__(self):
        return len(self.records)
    
    def __iter__(self):
        return iter(self.records)
    
    def __getitem__(self, index):
        return self.records[index]


class Neo4jEngine(GraphEngine):
    """
    Motor de execução Neo4j para o KOA Framework.
    
    Funcionalidades:
    - Conexão com Neo4j
    - Execução de queries Cypher
    - Criação de índices
    - Batch operations
    - Transações
    - Estatísticas do grafo
    
    Example:
        ```python
        engine = Neo4jEngine(uri="bolt://localhost:7687")
        
        # Criar conceito
        engine.create_node("Conceito", {"id": "ai", "nome": "Artificial Intelligence"})
        
        # Query Cypher
        results = engine.query("MATCH (c:Conceito) RETURN c.nome LIMIT 5")
        
        # Estatísticas
        stats = engine.get_statistics()
        print(f"Total nodes: {stats['total_nodes']}")
        ```
    """
    
    def __init__(
        self,
        uri: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        database: str = "neo4j",
        driver: Optional[Driver] = None
    ):
        """
        Inicializa engine Neo4j.
        
        Args:
            uri: URI do Neo4j (ex: bolt://localhost:7687)
            user: Usuário (padrão: env NEO4J_USER)
            password: Senha (padrão: env NEO4J_PASSWORD)
            database: Nome do database
            driver: Driver Neo4j existente (opcional)
        """
        if driver is not None:
            self.driver = driver
            self._owns_driver = False
        else:
            uri = uri or os.getenv("NEO4J_URI", "bolt://localhost:7687")
            user = user or os.getenv("NEO4J_USER", "neo4j")
            password = password or os.getenv("NEO4J_PASSWORD", "neo4j")
            
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
            self._owns_driver = True
        
        self.database = database
        logger.info(f"Neo4j engine initialized for database '{database}'")
    
    def close(self):
        """Fecha conexão com Neo4j."""
        if self._owns_driver and self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
    
    # =========================================================================
    # Query Execution
    # =========================================================================
    
    def query(
        self,
        cypher: str,
        parameters: Optional[Dict[str, Any]] = None,
        database: Optional[str] = None
    ) -> GraphQueryResult:
        """
        Executa query Cypher.
        
        Args:
            cypher: Query Cypher
            parameters: Parâmetros da query
            database: Database (usa padrão se None)
        
        Returns:
            GraphQueryResult com resultados
        """
        db = database or self.database
        params = parameters or {}
        
        with self.driver.session(database=db) as session:
            result = session.run(cypher, params)
            records = [dict(record) for record in result]
            
            # Captura summary se disponível
            summary = None
            if hasattr(result, 'consume'):
                consumed = result.consume()
                summary = {
                    'counters': consumed.counters,
                    'query_type': consumed.query_type,
                }
            
            return GraphQueryResult(records=records, summary=summary)
    
    def execute_write(
        self,
        cypher: str,
        parameters: Optional[Dict[str, Any]] = None,
        database: Optional[str] = None
    ) -> GraphQueryResult:
        """
        Executa query de escrita (CREATE, MERGE, SET, DELETE).
        
        Args:
            cypher: Query Cypher de escrita
            parameters: Parâmetros
            database: Database
        
        Returns:
            GraphQueryResult
        """
        return self.query(cypher, parameters, database)
    
    def transaction(
        self,
        work_func: Callable[[Session], Any],
        database: Optional[str] = None
    ) -> Any:
        """
        Executa função dentro de uma transação.
        
        Args:
            work_func: Função que recebe Session e executa operações
            database: Database
        
        Returns:
            Resultado da work_func
        """
        db = database or self.database
        
        with self.driver.session(database=db) as session:
            return session.execute_write(work_func)
    
    # =========================================================================
    # Convenience Methods (Node/Relationship Creation)
    # =========================================================================
    
    def create_node(
        self,
        label: str,
        properties: Dict[str, Any],
        merge: bool = False
    ) -> GraphQueryResult:
        """
        Cria ou faz merge de um node.
        
        Args:
            label: Label do node (ex: "Conceito")
            properties: Propriedades do node
            merge: Se True usa MERGE, se False usa CREATE
        
        Returns:
            GraphQueryResult
        """
        # Monta string de propriedades
        props_str = ", ".join([f"{k}: ${k}" for k in properties.keys()])
        
        operation = "MERGE" if merge else "CREATE"
        cypher = f"{operation} (n:{label} {{{props_str}}}) RETURN n"
        
        return self.execute_write(cypher, properties)
    
    def create_relationship(
        self,
        from_label: str,
        from_id_prop: str,
        from_id_value: Any,
        to_label: str,
        to_id_prop: str,
        to_id_value: Any,
        rel_type: str,
        rel_properties: Optional[Dict[str, Any]] = None,
        merge: bool = True
    ) -> GraphQueryResult:
        """
        Cria relacionamento entre dois nodes.
        
        Args:
            from_label: Label do node origem
            from_id_prop: Propriedade de identificação (ex: "id")
            from_id_value: Valor da propriedade
            to_label: Label do node destino
            to_id_prop: Propriedade de identificação
            to_id_value: Valor
            rel_type: Tipo do relacionamento (ex: "BENEFICIA")
            rel_properties: Propriedades do relacionamento
            merge: Se True usa MERGE
        
        Returns:
            GraphQueryResult
        """
        operation = "MERGE" if merge else "CREATE"
        
        # Propriedades do relacionamento
        if rel_properties and not merge:
            # Para CREATE, adiciona propriedades na criação
            props_str = ", ".join([f"{k}: ${k}" for k in rel_properties.keys()])
            rel_props_clause = f" {{{props_str}}}"
            set_clause = ""
        elif rel_properties and merge:
            # Para MERGE, usa SET para garantir atualização
            rel_props_clause = ""
            props_str = ", ".join([f"r.{k} = ${k}" for k in rel_properties.keys()])
            set_clause = f"\n        SET {props_str}"
        else:
            rel_props_clause = ""
            set_clause = ""
        
        cypher = f"""
        MATCH (from:{from_label} {{{from_id_prop}: $from_id}})
        MATCH (to:{to_label} {{{to_id_prop}: $to_id}})
        {operation} (from)-[r:{rel_type}{rel_props_clause}]->(to){set_clause}
        RETURN r
        """
        
        params = {
            'from_id': from_id_value,
            'to_id': to_id_value,
            **(rel_properties or {})
        }
        
        return self.execute_write(cypher, params)
    
    def batch_create_nodes(
        self,
        label: str,
        nodes: List[Dict[str, Any]],
        merge: bool = True,
        batch_size: int = 1000
    ) -> int:
        """
        Cria múltiplos nodes em batch.
        
        Args:
            label: Label dos nodes
            nodes: Lista de dicts com propriedades
            merge: Se True usa MERGE
            batch_size: Tamanho do batch
        
        Returns:
            Total de nodes criados
        """
        operation = "MERGE" if merge else "CREATE"
        total_created = 0
        
        for i in range(0, len(nodes), batch_size):
            batch = nodes[i:i + batch_size]
            
            cypher = f"""
            UNWIND $batch as node
            {operation} (n:{label})
            SET n = node
            """
            
            result = self.execute_write(cypher, {'batch': batch})
            total_created += len(batch)
            
            if (i + batch_size) % 10000 == 0:
                logger.info(f"Created {i + batch_size} nodes...")
        
        logger.info(f"Batch create completed: {total_created} nodes")
        return total_created
    
    # =========================================================================
    # Indexes
    # =========================================================================
    
    def create_index(
        self,
        label: str,
        property_name: str,
        index_name: Optional[str] = None
    ) -> GraphQueryResult:
        """
        Cria índice em uma propriedade.
        
        Args:
            label: Label do node
            property_name: Nome da propriedade
            index_name: Nome do índice (opcional)
        """
        idx_name = index_name or f"idx_{label}_{property_name}"
        cypher = f"""
        CREATE INDEX {idx_name} IF NOT EXISTS
        FOR (n:{label})
        ON (n.{property_name})
        """
        return self.execute_write(cypher)
    
    def create_constraint(
        self,
        label: str,
        property_name: str,
        constraint_type: str = "UNIQUE",
        constraint_name: Optional[str] = None
    ) -> GraphQueryResult:
        """
        Cria constraint.
        
        Args:
            label: Label
            property_name: Propriedade
            constraint_type: UNIQUE, EXISTS, etc.
            constraint_name: Nome do constraint
        """
        const_name = constraint_name or f"const_{label}_{property_name}"
        
        if constraint_type.upper() == "UNIQUE":
            cypher = f"""
            CREATE CONSTRAINT {const_name} IF NOT EXISTS
            FOR (n:{label})
            REQUIRE n.{property_name} IS UNIQUE
            """
        else:
            raise ValueError(f"Constraint type {constraint_type} not supported")
        
        return self.execute_write(cypher)
    
    # =========================================================================
    # Statistics & Introspection
    # =========================================================================
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Retorna estatísticas do grafo.
        
        Returns:
            Dict com: total_nodes, total_relationships, labels, rel_types
        """
        stats = {}
        
        # Total nodes
        result = self.query("MATCH (n) RETURN count(n) as total")
        stats['total_nodes'] = result[0]['total'] if result else 0
        
        # Total relationships
        result = self.query("MATCH ()-[r]->() RETURN count(r) as total")
        stats['total_relationships'] = result[0]['total'] if result else 0
        
        # Labels
        result = self.query("CALL db.labels()")
        stats['labels'] = [r['label'] for r in result]
        
        # Relationship types
        result = self.query("CALL db.relationshipTypes()")
        stats['relationship_types'] = [r['relationshipType'] for r in result]
        
        return stats
    
    def get_node_count(self, label: Optional[str] = None) -> int:
        """Retorna contagem de nodes (com ou sem label)."""
        if label:
            result = self.query(f"MATCH (n:{label}) RETURN count(n) as total")
        else:
            result = self.query("MATCH (n) RETURN count(n) as total")
        
        return result[0]['total'] if result else 0
    
    def get_relationship_count(self, rel_type: Optional[str] = None) -> int:
        """Retorna contagem de relacionamentos."""
        if rel_type:
            result = self.query(f"MATCH ()-[r:{rel_type}]->() RETURN count(r) as total")
        else:
            result = self.query("MATCH ()-[r]->() RETURN count(r) as total")
        
        return result[0]['total'] if result else 0
    
    def clear_database(self, confirm: bool = False):
        """
        APAGA TODOS OS DADOS do database.
        
        Args:
            confirm: Deve ser True para executar (safety check)
        """
        if not confirm:
            raise ValueError("Must pass confirm=True to clear database")
        
        logger.warning("⚠️  CLEARING ALL DATA FROM DATABASE!")
        
        # Apaga em batches para não travar
        while True:
            result = self.execute_write("MATCH (n) WITH n LIMIT 10000 DETACH DELETE n RETURN count(n) as deleted")
            deleted = result[0]['deleted'] if result else 0
            
            if deleted == 0:
                break
            
            logger.info(f"Deleted {deleted} nodes...")
        
        logger.info("Database cleared")


# =========================================================================
# Utility Functions
# =========================================================================

def normalize_relationship_type(tipo: str) -> str:
    """
    Normaliza tipo de relacionamento para formato Neo4j.
    
    Ex: "hierarquia" -> "HIERARQUIA"
        "tipo de" -> "TIPO_DE"
    """
    return tipo.upper().replace(" ", "_").replace("-", "_")


def format_cypher_properties(props: Dict[str, Any]) -> str:
    """
    Formata dict de propriedades para query Cypher.
    
    Ex: {"id": "ai", "nome": "Artificial Intelligence"}
        -> "id: 'ai', nome: 'Artificial Intelligence'"
    """
    parts = []
    for key, value in props.items():
        if isinstance(value, str):
            parts.append(f"{key}: '{value}'")
        elif isinstance(value, (int, float)):
            parts.append(f"{key}: {value}")
        elif isinstance(value, bool):
            parts.append(f"{key}: {str(value).lower()}")
        else:
            parts.append(f"{key}: '{str(value)}'")
    
    return ", ".join(parts)
