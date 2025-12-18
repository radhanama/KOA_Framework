"""
LoadPrologKBJob - Generic job to load Prolog knowledge base files

Loads Prolog files from a directory using PrologEngine with configurable patterns.
"""
import logging
from pathlib import Path
from typing import Optional, List
from ..job import Job
from ..box import Box
from ...prolog.engine import PrologEngine

logger = logging.getLogger(__name__)


class LoadPrologKBJob(Job):
    """
    Generic job to load Prolog knowledge base files into PrologEngine.
    
    This job:
    1. Creates or reuses a PrologEngine from box.artifacts
    2. Loads Prolog files matching specified patterns
    3. Stores the engine back in box.artifacts['prolog_engine']
    
    Box input:
        - prolog_kb_path: Path to the knowledge base directory
        - prolog_engine: (optional) Existing PrologEngine to reuse
        
    Box output:
        - prolog_engine: PrologEngine instance with loaded KB
    
    Configuration:
        - core_files: List of core file names to load first (e.g., ['core.pl', 'rules.pl'])
        - exclude_patterns: List of file patterns to exclude (e.g., ['test_*.pl'])
        - file_extension: File extension to search for (default: '.pl')
    """
    
    def __init__(
        self,
        core_files: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None,
        file_extension: str = '.pl'
    ):
        """
        Initialize the job.
        
        Args:
            core_files: Optional list of core files to load first (in order)
            exclude_patterns: Optional list of filename patterns to exclude
            file_extension: File extension to search for (default: '.pl')
        """
        super().__init__()
        self.core_files = core_files or []
        self.exclude_patterns = exclude_patterns or []
        self.file_extension = file_extension
    
    def validate(self, box: Box) -> bool:
        """
        Validate that prolog_kb_path is provided in the box.
        
        Args:
            box: Box with artifacts
            
        Returns:
            True if prolog_kb_path exists in box.artifacts
        """
        if 'prolog_kb_path' not in box.artifacts:
            logger.warning("prolog_kb_path not found in box.artifacts")
            return False
        
        kb_path = box.artifacts['prolog_kb_path']
        if not isinstance(kb_path, Path):
            kb_path = Path(kb_path)
        
        if not kb_path.exists():
            logger.warning(f"Prolog KB path does not exist: {kb_path}")
            return False
        
        return True
    
    def execute(self, box: Box) -> Box:
        """
        Load Prolog files from the knowledge base directory.
        
        Args:
            box: Box with artifacts
            
        Returns:
            Updated box with prolog_engine
        """
        kb_path = box.artifacts['prolog_kb_path']
        if not isinstance(kb_path, Path):
            kb_path = Path(kb_path)
        
        # Create or reuse PrologEngine
        if 'prolog_engine' not in box.artifacts:
            box.artifacts['prolog_engine'] = PrologEngine()
        
        prolog_engine = box.artifacts['prolog_engine']
        
        # Identify files to load
        files_to_load = []
        
        # Load core files first (in order)
        for core_file in self.core_files:
            file_path = kb_path / core_file
            if file_path.exists():
                files_to_load.append(file_path)
            else:
                logger.warning(f"Core file not found: {core_file}")
        
        # Load remaining files (excluding core files and excluded patterns)
        for file_path in kb_path.glob(f"*{self.file_extension}"):
            # Skip if already loaded as core file
            if file_path.name in self.core_files:
                continue
            
            # Skip if matches exclude pattern
            if any(self._matches_pattern(file_path.name, pattern) for pattern in self.exclude_patterns):
                continue
            
            files_to_load.append(file_path)
        
        # Load files using PrologEngine (efficient temp file method)
        loaded_count = 0
        for file_path in files_to_load:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    code = f.read()
                prolog_engine.load_from_string(code, use_temp_file=True)
                logger.info(f"Loaded Prolog file: {file_path.name}")
                loaded_count += 1
            except Exception as e:
                logger.warning(f"Failed to load {file_path.name}: {e}")
        
        logger.info(f"Loaded {loaded_count} Prolog files from {kb_path}")
        return box
    
    def _matches_pattern(self, filename: str, pattern: str) -> bool:
        """
        Check if filename matches a pattern (supports wildcards).
        
        Args:
            filename: Filename to check
            pattern: Pattern with optional wildcards (e.g., 'test_*.pl')
            
        Returns:
            True if filename matches pattern
        """
        import re
        # Convert glob pattern to regex
        regex_pattern = pattern.replace('.', r'\.').replace('*', '.*').replace('?', '.')
        return bool(re.match(f'^{regex_pattern}$', filename))
