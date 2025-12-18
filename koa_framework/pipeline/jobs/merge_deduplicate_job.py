"""
MergeDeduplicateJob - Generic job to merge and deduplicate lists

Combines multiple lists from box.artifacts, removes duplicates by ID field,
and optionally sorts the result.
"""
import logging
from typing import Optional, List, Callable, Any
from ..job import Job
from ..box import Box

logger = logging.getLogger(__name__)


class MergeDeduplicateJob(Job):
    """
    Generic job to merge multiple lists and remove duplicates.
    
    This job:
    1. Reads multiple lists from box.artifacts
    2. Merges them with priority order (first list has highest priority)
    3. Deduplicates by specified ID field
    4. Optionally sorts the result
    5. Stores merged list in box.artifacts
    
    Box input:
        - {input_keys}: Lists to merge (e.g., 'primary_list', 'secondary_list')
        
    Box output:
        - {output_key}: Merged and deduplicated list
    
    Configuration:
        - input_keys: List of keys in box.artifacts to merge (in priority order)
        - output_key: Key to store the merged result
        - id_field: Field name to use for deduplication (default: 'id')
        - sort_key: Optional key/callable for sorting (default: None)
        - reverse_sort: Whether to reverse sort order (default: False)
    
    Example:
        # Merge productions with duplicates removed
        job = MergeDeduplicateJob(
            input_keys=['producoes_diretas', 'producoes_inferidas'],
            output_key='producoes',
            id_field='id',
            sort_key=lambda p: (p.get('ano') or 0, p.get('titulo', '')),
            reverse_sort=True
        )
    """
    
    def __init__(
        self,
        input_keys: List[str],
        output_key: str,
        id_field: str = 'id',
        sort_key: Optional[Any] = None,
        reverse_sort: bool = False
    ):
        """
        Initialize the job.
        
        Args:
            input_keys: List of keys in box.artifacts to merge (priority order)
            output_key: Key to store the merged result
            id_field: Field name for deduplication (default: 'id')
            sort_key: Key or callable for sorting (default: None)
            reverse_sort: Whether to reverse sort (default: False)
        """
        super().__init__()
        self.input_keys = input_keys
        self.output_key = output_key
        self.id_field = id_field
        self.sort_key = sort_key
        self.reverse_sort = reverse_sort
    
    def validate(self, box: Box) -> bool:
        """
        Validate that at least one input key exists.
        Initialize missing keys as empty lists.
        
        Args:
            box: Box with artifacts
            
        Returns:
            True (always valid, initializes missing lists)
        """
        # Initialize missing input keys as empty lists
        for key in self.input_keys:
            if key not in box.artifacts:
                box.artifacts[key] = []
                logger.debug(f"Initialized missing input key '{key}' as empty list")
        
        return True
    
    def execute(self, box: Box) -> Box:
        """
        Merge and deduplicate lists.
        
        Args:
            box: Box with artifacts
            
        Returns:
            Updated box with merged list
        """
        # Collect all items from input lists
        all_items = []
        item_counts = {}
        
        for key in self.input_keys:
            items = box.artifacts.get(key, [])
            all_items.append((key, items))
            item_counts[key] = len(items)
        
        # Deduplicate by ID field (first occurrence wins - priority order)
        seen_ids = set()
        merged_list = []
        
        for key, items in all_items:
            for item in items:
                if not isinstance(item, dict):
                    logger.warning(f"Skipping non-dict item in '{key}': {type(item)}")
                    continue
                
                item_id = item.get(self.id_field)
                if item_id is None:
                    logger.warning(f"Item missing '{self.id_field}' field in '{key}', skipping")
                    continue
                
                if item_id not in seen_ids:
                    seen_ids.add(item_id)
                    merged_list.append(item)
        
        # Sort if sort_key provided
        if self.sort_key is not None:
            try:
                merged_list.sort(key=self.sort_key, reverse=self.reverse_sort)
            except Exception as e:
                logger.warning(f"Failed to sort merged list: {e}")
        
        # Store in box
        box.artifacts[self.output_key] = merged_list
        
        # Log summary
        total_input = sum(item_counts.values())
        duplicates_removed = total_input - len(merged_list)
        
        logger.info(f"Merged {len(merged_list)} unique items into '{self.output_key}'")
        for key, count in item_counts.items():
            logger.info(f"  - {key}: {count} items")
        if duplicates_removed > 0:
            logger.info(f"  - Removed {duplicates_removed} duplicates")
        
        return box
