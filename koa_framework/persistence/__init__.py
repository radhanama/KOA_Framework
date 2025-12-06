"""Persistence layer for KOA Framework."""

from .persister import Persister
from .prolog_persister import PrologPersister

__all__ = [
    'Persister',
    'PrologPersister',
]
