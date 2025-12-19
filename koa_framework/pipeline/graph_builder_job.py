"""Generic graph builder job for KOA Framework."""

import logging
from typing import List, Dict, Any, Optional
from abc import abstractmethod

from koa_framework.graph import Neo4jEngine
from .job import Job
from .box import Box

logger = logging.getLogger(__name__)


class GenericGraphBuilderJob(Job):
    """
    Generic graph builder for any domain.
    
    Subclasses should:
    - Define node labels and property mappings
    - Specify relationship types
    - Implement domain-specific validation
    """
    
    def __init__(self, neo4j_driver=None, node_label: str = "Node", 
                 entity_label: str = "Entity", relationship_type: str = "RELATES_TO"):
        """
        Initialize generic graph builder.
        
        Args:
            neo4j_driver: Neo4j driver instance
            node_label: Label for main nodes
            entity_label: Label for related entities
            relationship_type: Type of relationship to create
        """
        self.engine = Neo4jEngine(driver=neo4j_driver) if neo4j_driver else None
        self.node_label = node_label
        self.entity_label = entity_label
        self.relationship_type = relationship_type
        self.stats = {"processed": 0, "successful": 0, "failed": 0}
        self._create_indexes()
    
    def _create_indexes(self):
        """Create indexes for performance."""
        try:
            self.engine.create_index(self.node_label, "id")
            self.engine.create_index(self.entity_label, "name")
            logger.info(f"Indexes created for {self.node_label} and {self.entity_label}")
        except Exception as e:
            logger.warning(f"Indexes may already exist: {e}")
    
    def validate(self, box: Box) -> bool:
        """Validate KOA Job prerequisites."""
        return self.engine is not None
    
    def execute(self, box: Box) -> Box:
        """Execute KOA Job."""
        items = box.artifacts.get('items', [])
        results = self.run(items)
        box.artifacts['graph_builder_results'] = results
        return box
    
    @abstractmethod
    def validate_item(self, item: Dict[str, Any]) -> bool:
        """
        Validate an item before adding to graph.
        
        Args:
            item: Item dictionary
        
        Returns:
            bool: True if valid
        """
        pass
    
    @abstractmethod
    def extract_entities(self, item: Dict[str, Any]) -> List[str]:
        """
        Extract entities from item.
        
        Args:
            item: Item dictionary
        
        Returns:
            List of entity names
        """
        pass
    
    def add_item(self, item_id: str, properties: Dict[str, Any], 
                 entities: List[str], relevance: float = 1.0) -> bool:
        """
        Add item and entities to graph.
        
        Args:
            item_id: Unique item identifier
            properties: Item properties
            entities: List of related entity names
            relevance: Base relevance score
        
        Returns:
            bool: Success status
        """
        try:
            # Create main node
            node_props = {'id': item_id, **properties}
            self.engine.create_node(self.node_label, node_props, merge=True)
            
            # Create entity nodes and relationships
            for entity in entities:
                if entity:
                    entity_props = {'name': entity}
                    self.engine.create_node(self.entity_label, entity_props, merge=True)
                    
                    self.engine.create_relationship(
                        self.node_label, "id", item_id,
                        self.entity_label, "name", entity,
                        self.relationship_type,
                        rel_properties={'relevance': relevance},
                        merge=True
                    )
            
            return True
            
        except Exception as e:
            logger.error(f"Error adding item {item_id}: {e}")
            return False
    
    def run(self, items: List[Dict[str, Any]]) -> Dict[str, int]:
        """
        Execute graph building.
        
        Args:
            items: List of items to add to graph
        
        Returns:
            Dict with execution statistics
        """
        logger.info(f"Starting GenericGraphBuilderJob with {len(items)} items")
        
        for item in items:
            self.stats['processed'] += 1
            
            if not self.validate_item(item):
                logger.warning(f"Invalid item: {item.get('id', 'unknown')}")
                self.stats['failed'] += 1
                continue
            
            entities = self.extract_entities(item)
            
            if self.add_item(
                item_id=item['id'],
                properties={k: v for k, v in item.items() if k != 'id'},
                entities=entities
            ):
                self.stats['successful'] += 1
            else:
                self.stats['failed'] += 1
        
        logger.info(f"Completed: {self.stats}")
        return self.stats.copy()
    
    def get_stats(self) -> Dict[str, int]:
        """Get job execution statistics."""
        return self.stats.copy()
    
    def reset_stats(self):
        """Reset statistics counters."""
        self.stats = {"processed": 0, "successful": 0, "failed": 0}
        
        logger.info(f"Completed: {self.stats}")
        return self.get_stats()
