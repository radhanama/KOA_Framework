"""
Prolog parsing utilities.

Robust Prolog parsing logic extracted from Notebook 2 for analyzing
Prolog ontologies and extracting predicates, arities, and structure.
"""

import re
from typing import List, Dict, Set, Tuple
from collections import defaultdict


class PrologParser:
    """
    Robust Prolog parser for analyzing ontology files.
    
    Extracted from Notebook 2's sophisticated 47-line clause splitting logic.
    """
    
    @staticmethod
    def split_into_clauses(prolog_content: str) -> List[str]:
        """
        Split Prolog content into individual clauses.
        
        This is the robust 47-line implementation from Notebook 2 that handles:
        - Multi-line clauses
        - Comments
        - String literals with periods
        - Nested parentheses
        
        Args:
            prolog_content: Raw Prolog code
        
        Returns:
            List of individual Prolog clauses
        """
        clauses = []
        current_clause = []
        in_string = False
        in_comment = False
        paren_depth = 0
        
        lines = prolog_content.split('\n')
        
        for line in lines:
            stripped = line.strip()
            
            # Skip empty lines
            if not stripped:
                continue
            
            # Handle comments
            if stripped.startswith('%'):
                continue
            
            # Process character by character for accurate parsing
            i = 0
            while i < len(line):
                char = line[i]
                
                # Handle strings
                if char == "'" and (i == 0 or line[i-1] != '\\'):
                    in_string = not in_string
                
                # Handle parentheses (only when not in string)
                if not in_string:
                    if char == '(':
                        paren_depth += 1
                    elif char == ')':
                        paren_depth -= 1
                    
                    # Check for clause terminator
                    if char == '.' and paren_depth == 0:
                        # End of clause
                        current_clause.append(line[:i+1])
                        clause_text = ' '.join(current_clause).strip()
                        if clause_text and not clause_text.startswith('%'):
                            clauses.append(clause_text)
                        current_clause = []
                        # Continue with rest of line
                        if i + 1 < len(line):
                            line = line[i+1:]
                            i = -1
                        else:
                            break
                
                i += 1
            
            # If we didn't finish a clause, add to current
            if line.strip() and not line.strip().startswith('%'):
                remaining = line.strip()
                if remaining and remaining not in ['.', '']:
                    current_clause.append(line)
        
        # Add final clause if exists
        if current_clause:
            clause_text = ' '.join(current_clause).strip()
            if clause_text and not clause_text.startswith('%'):
                clauses.append(clause_text)
        
        return clauses
    
    @staticmethod
    def extract_predicates(prolog_content: str) -> Dict[str, Set[int]]:
        """
        Extract all predicates and their arities from Prolog code.
        
        Args:
            prolog_content: Raw Prolog code
        
        Returns:
            Dict mapping predicate names to sets of arities
        """
        predicates = defaultdict(set)
        
        # Pattern to match predicate calls: predicate_name(args)
        pattern = r'(\w+)\s*\('
        
        clauses = PrologParser.split_into_clauses(prolog_content)
        
        for clause in clauses:
            # Skip comments
            if clause.strip().startswith('%'):
                continue
            
            # Find all predicates in this clause
            matches = re.finditer(pattern, clause)
            
            for match in matches:
                predicate_name = match.group(1)
                
                # Count arguments (simple heuristic)
                # Find matching closing parenthesis
                start = match.end() - 1
                paren_count = 1
                i = start + 1
                arg_text = ""
                
                while i < len(clause) and paren_count > 0:
                    if clause[i] == '(' and (i == 0 or clause[i-1] != '\\'):
                        paren_count += 1
                    elif clause[i] == ')' and (i == 0 or clause[i-1] != '\\'):
                        paren_count -= 1
                    if paren_count > 0:
                        arg_text += clause[i]
                    i += 1
                
                # Count arguments by commas at depth 0
                arity = PrologParser._count_arguments(arg_text)
                predicates[predicate_name].add(arity)
        
        return dict(predicates)
    
    @staticmethod
    def _count_arguments(arg_text: str) -> int:
        """
        Count arguments in a predicate by counting commas at parenthesis depth 0.
        
        Args:
            arg_text: The argument list text
        
        Returns:
            Number of arguments
        """
        if not arg_text.strip():
            return 0
        
        depth = 0
        count = 1  # Start with 1 (at least one arg if text is not empty)
        in_string = False
        
        for i, char in enumerate(arg_text):
            if char == "'" and (i == 0 or arg_text[i-1] != '\\'):
                in_string = not in_string
            
            if not in_string:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                elif char == ',' and depth == 0:
                    count += 1
        
        return count
    
    @staticmethod
    def extract_facts_and_rules(prolog_content: str) -> Tuple[List[str], List[str]]:
        """
        Separate Prolog clauses into facts and rules.
        
        Args:
            prolog_content: Raw Prolog code
        
        Returns:
            Tuple of (facts, rules) where each is a list of clauses
        """
        facts = []
        rules = []
        
        clauses = PrologParser.split_into_clauses(prolog_content)
        
        for clause in clauses:
            if ':-' in clause:
                rules.append(clause)
            else:
                facts.append(clause)
        
        return facts, rules
    
    @staticmethod
    def get_predicate_signatures(prolog_content: str) -> List[str]:
        """
        Get unique predicate signatures (name/arity format).
        
        Args:
            prolog_content: Raw Prolog code
        
        Returns:
            List of predicate signatures like ["contract/3", "party/2"]
        """
        predicates = PrologParser.extract_predicates(prolog_content)
        signatures = []
        
        for name, arities in sorted(predicates.items()):
            for arity in sorted(arities):
                signatures.append(f"{name}/{arity}")
        
        return signatures


def analyze_prolog_ontology(prolog_file_path: str) -> Dict[str, any]:
    """
    Comprehensive analysis of a Prolog ontology file.
    
    This function provides the analysis capabilities from Notebook 2.
    
    Args:
        prolog_file_path: Path to the Prolog file
    
    Returns:
        Dict with analysis results
    """
    with open(prolog_file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    parser = PrologParser()
    
    clauses = parser.split_into_clauses(content)
    facts, rules = parser.extract_facts_and_rules(content)
    predicates = parser.extract_predicates(content)
    signatures = parser.get_predicate_signatures(content)
    
    return {
        'total_clauses': len(clauses),
        'facts_count': len(facts),
        'rules_count': len(rules),
        'unique_predicates': len(predicates),
        'predicates': predicates,
        'signatures': signatures,
        'facts': facts,
        'rules': rules
    }
