"""
Ontology Bootstrapping
.pl gold model → frozen TBox (Prolog schema)

Based on new_notebooks/2_KOA_Ontology_Bootstrapping.ipynb

This is PURE PYTHON — no LLM calls.
It parses a Prolog model from the onboarding step and extracts:
- Predicate signatures (name/arity)
- Allowed metadata keys (from contract_metadata/3)
- Allowed fact types (from contract_clause_fact/5)
And generates a frozen TBox module.
"""

import re
from collections import Counter
from pathlib import Path


def _sanitize_text(text: str) -> str:
    """Remove control characters that break Prolog parsing."""
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', ' ', text)


def split_prolog_clauses(text: str) -> list[str]:
    """
    Split raw Prolog text into individual clauses.
    Handles quoted strings (single and double) and treats '.' followed by
    whitespace/EOF as clause terminator.
    """
    text = _sanitize_text(text)
    clauses = []
    current = []
    in_single_quote = False
    in_double_quote = False
    i = 0
    
    while i < len(text):
        ch = text[i]
        
        # Handle escaping inside quotes
        if ch == '\\' and (in_single_quote or in_double_quote) and i + 1 < len(text):
            current.append(ch)
            current.append(text[i + 1])
            i += 2
            continue
        
        # Toggle single quotes
        if ch == "'" and not in_double_quote:
            in_single_quote = not in_single_quote
            current.append(ch)
            i += 1
            continue
        
        # Toggle double quotes
        if ch == '"' and not in_single_quote:
            in_double_quote = not in_double_quote
            current.append(ch)
            i += 1
            continue
        
        # Inside quotes — just consume
        if in_single_quote or in_double_quote:
            current.append(ch)
            i += 1
            continue
        
        # Skip single-line comments
        if ch == '%':
            while i < len(text) and text[i] != '\n':
                i += 1
            continue
        
        # Skip block comments
        if ch == '/' and i + 1 < len(text) and text[i + 1] == '*':
            i += 2
            while i + 1 < len(text) and not (text[i] == '*' and text[i + 1] == '/'):
                i += 1
            i += 2
            continue
        
        current.append(ch)
        
        # Clause terminator: '.' followed by whitespace or EOF
        if ch == '.':
            next_i = i + 1
            if next_i >= len(text) or text[next_i] in (' ', '\t', '\n', '\r'):
                clause_text = ''.join(current).strip()
                if clause_text:
                    clauses.append(clause_text)
                current = []
        
        i += 1
    
    # Leftover
    leftover = ''.join(current).strip()
    if leftover:
        clauses.append(leftover)
    
    return clauses


def extract_predicate_head(clause: str) -> tuple[str, list[str]] | None:
    """
    Extract predicate name and arguments from a clause head.
    Returns (name, [arg1, arg2, ...]) or None if unparseable.
    """
    # Remove body (everything after :-)
    head = clause.split(':-')[0].strip()
    if head.endswith('.'):
        head = head[:-1].strip()
    
    if not head:
        return None
    
    # Find opening paren
    paren_pos = head.find('(')
    if paren_pos == -1:
        # Atom fact (no arguments)
        name = head.strip()
        if re.match(r'^[a-z_]\w*$', name):
            return (name, [])
        return None
    
    name = head[:paren_pos].strip()
    if not re.match(r'^[a-z_]\w*$', name):
        return None
    
    # Extract arguments — handle nested parens, brackets, quotes
    args_str = head[paren_pos + 1:]
    # Remove trailing )
    depth_paren = 1
    depth_bracket = 0
    in_sq = False
    in_dq = False
    args = []
    current_arg = []
    
    for j, c in enumerate(args_str):
        if c == '\\' and (in_sq or in_dq):
            current_arg.append(c)
            if j + 1 < len(args_str):
                current_arg.append(args_str[j + 1])
            continue
        
        if c == "'" and not in_dq:
            in_sq = not in_sq
        elif c == '"' and not in_sq:
            in_dq = not in_dq
        
        if in_sq or in_dq:
            current_arg.append(c)
            continue
        
        if c == '(':
            depth_paren += 1
            current_arg.append(c)
        elif c == ')':
            depth_paren -= 1
            if depth_paren == 0:
                arg = ''.join(current_arg).strip()
                if arg:
                    args.append(arg)
                break
            current_arg.append(c)
        elif c == '[':
            depth_bracket += 1
            current_arg.append(c)
        elif c == ']':
            depth_bracket -= 1
            current_arg.append(c)
        elif c == ',' and depth_paren == 1 and depth_bracket == 0:
            arg = ''.join(current_arg).strip()
            if arg:
                args.append(arg)
            current_arg = []
        else:
            current_arg.append(c)
    
    return (name, args)


def collect_predicate_signatures(clauses: list[str]) -> dict[tuple[str, int], list[list[str]]]:
    """
    Collect predicate signatures from clauses.
    Returns dict of (name, arity) -> list of example argument lists (up to 3).
    """
    signatures: dict[tuple[str, int], list[list[str]]] = {}
    
    for clause in clauses:
        result = extract_predicate_head(clause)
        if result is None:
            continue
        name, args = result
        key = (name, len(args))
        if key not in signatures:
            signatures[key] = []
        if len(signatures[key]) < 3:
            signatures[key].append(args)
    
    return signatures


def extract_metadata_keys(prolog_text: str) -> set[str]:
    """
    Extract allowed metadata keys from contract_metadata/3 facts.
    Pattern: contract_metadata(Contract, Key, Value)
    """
    pattern = r"contract_metadata\s*\(\s*[^,]+\s*,\s*(['\"]?)(\w+)\1\s*,"
    matches = re.findall(pattern, prolog_text)
    return {m[1] for m in matches}


def extract_fact_types(prolog_text: str) -> set[str]:
    """
    Extract allowed fact types from contract_clause_fact/5 facts.
    Pattern: contract_clause_fact(Contract, ClauseId, FactType, Data, Evidence)
    """
    pattern = r"contract_clause_fact\s*\(\s*[^,]+\s*,\s*[^,]+\s*,\s*(['\"]?)(\w+)\1\s*,"
    matches = re.findall(pattern, prolog_text)
    return {m[1] for m in matches}


def generate_frozen_vocab_section(metadata_keys: set[str], fact_types: set[str]) -> str:
    """Generate frozen vocabulary section for the TBox."""
    lines = []
    lines.append("% ========== Frozen Vocabulary ==========")
    lines.append("")
    
    if metadata_keys:
        lines.append("% Allowed metadata keys (extracted from gold model)")
        for key in sorted(metadata_keys):
            lines.append(f"allowed_metadata_key({key}).")
        lines.append("")
    
    if fact_types:
        lines.append("% Allowed fact types (extracted from gold model)")
        for ft in sorted(fact_types):
            lines.append(f"allowed_fact_type({ft}).")
        lines.append("")
    
    # Fallback predicates
    lines.append("% Fallback predicates for raw/untyped data")
    lines.append("% contract_metadata_raw(ContractId, Key, Value, Source).")
    lines.append("% contract_clause_fact_raw(ContractId, ClauseId, FactType, Data, Evidence).")
    lines.append("")
    
    return "\n".join(lines)


def generate_prolog_tbox(
    signatures: dict[tuple[str, int], list[list[str]]],
    base_iri: str = "http://koa.framework/ontology",
    module_name: str = "koa_tbox"
) -> str:
    """
    Generate a TBox (schema-only) Prolog facts from predicate signatures.

    NOTE: We deliberately do NOT generate a :- module(...) declaration.
    A module declaration would isolate all predicates in a named module,
    making them invisible to the user module (default) and causing
    "KB carregada: 0 fatos" when queried via pyswip or plain SWI-Prolog.
    Instead, we emit :- discontiguous declarations so that SWI-Prolog does
    not warn about non-contiguous predicate definitions across merged files.
    """
    lines = []

    # Collect all predicate names/arities from signatures plus TBox-own predicates
    tbox_preds = [
        ("class", 1),
        ("predicate_signature", 2),
        ("datatype_property", 2),
        ("object_property", 2),
        ("domain", 2),
        ("range", 2),
        ("label", 2),
        # Predicates generated by guided onboarding (always present in final KB)
        ("domina_conceito", 2),
        ("tipo_contribuicao", 2),
        ("utiliza_metodo", 2),
        ("aplica_em", 2),
        ("conceito_vivo", 3),
        ("conceito_cso", 3),
        ("equivalente", 2),
    ]
    all_preds = list(tbox_preds) + [(name, arity) for (name, arity) in signatures.keys()
                                     if (name, arity) not in tbox_preds]

    lines.append(f"% Base IRI: {base_iri}")
    lines.append(f"% TBox bootstrap (module-free, user module)")
    lines.append("")
    lines.append("% discontiguous declarations — allow predicates to be spread across files")
    for pred_name, pred_arity in sorted(set(all_preds)):
        lines.append(f":- discontiguous {pred_name}/{pred_arity}.")
    lines.append("")
    
    # Contract class
    lines.append("% === Classes ===")
    lines.append("class(contract).")
    lines.append("label(contract, 'Contract').")
    lines.append("")
    
    # Predicate signatures and properties
    lines.append("% === Predicate Signatures ===")
    for (name, arity), examples in sorted(signatures.items()):
        lines.append(f"predicate_signature({name}, {arity}).")
        
        if arity == 1:
            lines.append(f"datatype_property({name}, 1).")
            lines.append(f"domain({name}, contract).")
            lines.append(f"range({name}, xsd_string).")
        elif arity >= 2:
            lines.append(f"object_property({name}, {arity}).")
            lines.append(f"domain({name}, contract).")
            lines.append(f"range({name}, thing).")
        
        lines.append(f"label({name}, '{name}').")
        lines.append("")
    
    return "\n".join(lines)


def generate_ontology_bootstrap(gold_model_path: str, output_path: str) -> str:
    """
    Main function: reads a gold .pl model and generates a frozen TBox.
    
    Args:
        gold_model_path: Path to a .pl file from onboarding
        output_path: Path to write the bootstrap .pl file
    
    Returns:
        The generated TBox content
    """
    # Read gold model
    with open(gold_model_path, 'r', encoding='utf-8') as f:
        prolog_text = f.read()
    
    # Parse
    clauses = split_prolog_clauses(prolog_text)
    signatures = collect_predicate_signatures(clauses)
    
    # Extract frozen vocabulary
    metadata_keys = extract_metadata_keys(prolog_text)
    fact_types = extract_fact_types(prolog_text)
    
    # Generate TBox
    tbox_content = generate_prolog_tbox(signatures)
    frozen_vocab = generate_frozen_vocab_section(metadata_keys, fact_types)
    
    full_content = tbox_content + "\n\n" + frozen_vocab
    
    # Write
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(full_content)
    
    return full_content
