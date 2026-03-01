"""Prolog utility functions shared across jobs.

Provides text normalisation helpers for generating valid Prolog atoms
and escaped strings.  Used by any job that produces ``.pl`` output.
"""

import re
import unicodedata


def to_prolog_atom(text: str) -> str:
    """Convert text to a valid Prolog atom (lowercase, underscore-separated).

    - Strips accents
    - Replaces non-alphanumeric with ``_``
    - Adds ``x_`` prefix if starts with a digit
    - Limits length to 100 characters

    >>> to_prolog_atom("Machine Learning")
    'machine_learning'
    >>> to_prolog_atom("3D Printing")
    'x_3d_printing'
    """
    if not text:
        return "unknown"

    text = str(text).lower().strip()

    # Strip accents via unicode decomposition
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))

    # Replace non-alphanumeric with underscore
    text = re.sub(r"[^a-z0-9]+", "_", text)
    text = text.strip("_")

    # Prefix if starts with digit
    if text and text[0].isdigit():
        text = "x_" + text

    # Limit length
    if len(text) > 100:
        text = text[:100]

    return text or "unknown"


def escape_prolog_string(text: str) -> str:
    """Escape a string for embedding in Prolog single-quoted atoms.

    - Escapes single quotes
    - Collapses whitespace
    - Removes newlines

    >>> escape_prolog_string("it's a 'test'")
    "it\\\\'s a \\\\'test\\\\'"
    """
    if not text:
        return ""
    text = text.replace("'", "\\'")
    text = text.replace("\n", " ").replace("\r", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def clean_llm_response(response: str) -> str:
    """Remove markdown code fences from an LLM response.

    >>> clean_llm_response("```json\\n{}\n```")
    '{}'
    """
    response = response.strip()
    if response.startswith("```"):
        lines = response.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return response
