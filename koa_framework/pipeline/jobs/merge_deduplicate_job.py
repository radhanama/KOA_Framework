"""
MergeDeduplicateJob — merge multiple lists and remove duplicates.

Combines lists from ``box.artifacts``, deduplicates by an ID field,
and optionally sorts the result.
"""
import logging
from typing import Optional, List, Dict, Any, Callable

from ..job import Job
from ..box import Box

logger = logging.getLogger(__name__)


class MergeDeduplicateJob(Job):
    """
    Generic job to merge multiple artifact lists and remove duplicates.

    Workflow:
        1. Read lists from ``box.artifacts`` keyed by *input_keys*
        2. Merge in priority order (first list wins on duplicates)
        3. Deduplicate by *id_field*
        4. Optionally sort
        5. Store in ``box.artifacts[output_key]``

    Constructor args:
        input_keys:     list of artifact keys to merge (priority order)
        output_key:     artifact key for the merged result
        id_field:       field used for deduplication (default ``'id'``)
        sort_key:       callable or key for sorting (default ``None``)
        reverse_sort:   reverse the sort order (default ``False``)
    """

    def __init__(
        self,
        input_keys: List[str],
        output_key: str,
        id_field: str = "id",
        sort_key: Optional[Any] = None,
        reverse_sort: bool = False,
    ):
        super().__init__()
        self.input_keys = input_keys
        self.output_key = output_key
        self.id_field = id_field
        self.sort_key = sort_key
        self.reverse_sort = reverse_sort

    # ── Validation ────────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        """Always valid — missing keys are initialised as empty lists."""
        for key in self.input_keys:
            if key not in box.artifacts:
                box.artifacts[key] = []
                logger.debug("Initialized missing input key '%s' as empty list", key)
        return True

    # ── Execution ─────────────────────────────────────────────────────────

    def execute(self, box: Box) -> Box:
        """Merge, deduplicate, optionally sort, and store the result."""
        source_lists = self._collect_source_lists(box)
        merged_items = self._deduplicate(source_lists)
        self._sort_in_place(merged_items)

        box.artifacts[self.output_key] = merged_items
        self._log_summary(source_lists, merged_items)
        return box

    # ── Helpers ───────────────────────────────────────────────────────────

    def _collect_source_lists(
        self, box: Box,
    ) -> List[tuple]:
        """Return a list of ``(key, items)`` pairs from box artifacts."""
        return [
            (key, box.artifacts.get(key, []))
            for key in self.input_keys
        ]

    def _deduplicate(
        self, source_lists: List[tuple],
    ) -> List[Dict[str, Any]]:
        """Merge all source lists, keeping the first occurrence of each ID."""
        seen_ids: set = set()
        merged: List[Dict[str, Any]] = []

        for source_key, items in source_lists:
            for item in items:
                if not isinstance(item, dict):
                    logger.warning(
                        "Skipping non-dict item in '%s': %s", source_key, type(item),
                    )
                    continue

                item_id = item.get(self.id_field)
                if item_id is None:
                    logger.warning(
                        "Item missing '%s' field in '%s', skipping",
                        self.id_field, source_key,
                    )
                    continue

                if item_id not in seen_ids:
                    seen_ids.add(item_id)
                    merged.append(item)

        return merged

    def _sort_in_place(self, items: List[Dict[str, Any]]) -> None:
        """Sort *items* in place if a sort key was configured."""
        if self.sort_key is None:
            return
        try:
            items.sort(key=self.sort_key, reverse=self.reverse_sort)
        except Exception as exc:
            logger.warning("Failed to sort merged list: %s", exc)

    def _log_summary(
        self,
        source_lists: List[tuple],
        merged_items: List[Dict[str, Any]],
    ) -> None:
        """Log a human-readable merge summary."""
        total_input = sum(len(items) for _, items in source_lists)
        duplicates_removed = total_input - len(merged_items)

        logger.info("Merged %d unique items into '%s'", len(merged_items), self.output_key)
        for source_key, items in source_lists:
            logger.info("  - %s: %d items", source_key, len(items))
        if duplicates_removed > 0:
            logger.info("  - Removed %d duplicates", duplicates_removed)
