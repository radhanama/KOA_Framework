"""KOA Framework — shared utility functions."""

from .prolog_utils import to_prolog_atom, escape_prolog_string, clean_llm_response

__all__ = [
    "to_prolog_atom",
    "escape_prolog_string",
    "clean_llm_response",
]
