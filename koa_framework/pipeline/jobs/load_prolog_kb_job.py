"""
LoadPrologKBJob — load Prolog knowledge-base files into PrologEngine.

Scans a directory for ``.pl`` files, loads core files first (in order),
then the remaining files, skipping any that match exclude patterns.
"""
import re
import logging
from pathlib import Path
from typing import Optional, List

from ..job import Job
from ..box import Box
from ...prolog.engine import PrologEngine

logger = logging.getLogger(__name__)


class LoadPrologKBJob(Job):
    """
    Load Prolog KB files from a directory into a ``PrologEngine``.

    Workflow:
        1. Create or reuse a ``PrologEngine`` from ``box.artifacts``
        2. Load *core_files* first (preserving order)
        3. Load remaining ``*.pl`` files (excluding core and excluded patterns)
        4. Store the engine in ``box.artifacts['prolog_engine']``

    Box input:
        - prolog_kb_path:  path to the knowledge-base directory
        - prolog_engine:   (optional) existing engine to reuse

    Box output:
        - prolog_engine:   ``PrologEngine`` instance with loaded KB

    Constructor args:
        core_files:        file names to load first, in order
        exclude_patterns:  glob-style patterns to skip (e.g. ``'test_*.pl'``)
        file_extension:    extension to scan for (default ``'.pl'``)
    """

    def __init__(
        self,
        core_files: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None,
        file_extension: str = ".pl",
    ):
        super().__init__()
        self.core_files = core_files or []
        self.exclude_patterns = exclude_patterns or []
        self.file_extension = file_extension

    # ── Validation ────────────────────────────────────────────────────────

    def validate(self, box: Box) -> bool:
        """Return *True* when *prolog_kb_path* exists and points to a real directory."""
        if "prolog_kb_path" not in box.artifacts:
            logger.warning("prolog_kb_path not found in box.artifacts")
            return False

        kb_path = Path(box.artifacts["prolog_kb_path"])
        if not kb_path.exists():
            logger.warning("Prolog KB path does not exist: %s", kb_path)
            return False

        return True

    # ── Execution ─────────────────────────────────────────────────────────

    def execute(self, box: Box) -> Box:
        """Discover and load all applicable Prolog files."""
        kb_directory = Path(box.artifacts["prolog_kb_path"])
        prolog_engine = self._get_or_create_engine(box)

        files_to_load = self._collect_files(kb_directory)
        loaded_count = self._load_all_files(prolog_engine, files_to_load)

        logger.info("Loaded %d Prolog files from %s", loaded_count, kb_directory)
        return box

    # ── File discovery ────────────────────────────────────────────────────

    def _collect_files(self, kb_directory: Path) -> List[Path]:
        """Return an ordered list of Prolog files to load."""
        files: List[Path] = []

        # Core files first (preserve declared order)
        for core_filename in self.core_files:
            core_path = kb_directory / core_filename
            if core_path.exists():
                files.append(core_path)
            else:
                logger.warning("Core file not found: %s", core_filename)

        # Remaining files (alphabetical), skipping core and excluded
        for prolog_file in sorted(kb_directory.glob(f"*{self.file_extension}")):
            if prolog_file.name in self.core_files:
                continue
            if self._is_excluded(prolog_file.name):
                continue
            files.append(prolog_file)

        return files

    def _is_excluded(self, filename: str) -> bool:
        """Return *True* if *filename* matches any configured exclude pattern."""
        return any(
            _glob_matches(filename, pattern)
            for pattern in self.exclude_patterns
        )

    # ── Loading ───────────────────────────────────────────────────────────

    @staticmethod
    def _get_or_create_engine(box: Box) -> PrologEngine:
        """Reuse the engine from box or create a fresh one."""
        if "prolog_engine" not in box.artifacts:
            box.artifacts["prolog_engine"] = PrologEngine()
        return box.artifacts["prolog_engine"]

    @staticmethod
    def _load_all_files(
        prolog_engine: PrologEngine, files: List[Path],
    ) -> int:
        """Load each file into *prolog_engine*. Return the count of successes."""
        loaded_count = 0
        for prolog_file in files:
            try:
                prolog_source = prolog_file.read_text(encoding="utf-8")
                prolog_engine.load_from_string(prolog_source, use_temp_file=True)
                logger.info("Loaded Prolog file: %s", prolog_file.name)
                loaded_count += 1
            except Exception as exc:
                logger.warning("Failed to load %s: %s", prolog_file.name, exc)
        return loaded_count


# ── Module-level helpers ─────────────────────────────────────────────────

def _glob_matches(filename: str, glob_pattern: str) -> bool:
    """Check whether *filename* matches a simple glob pattern (``*`` and ``?``)."""
    regex = glob_pattern.replace(".", r"\.").replace("*", ".*").replace("?", ".")
    return bool(re.match(f"^{regex}$", filename))
