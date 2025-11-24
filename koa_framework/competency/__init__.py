"""Componentes relacionados às competências da KOA."""

from .enricher import CompetencyBasedEnricher
from .questions import CompetencyQuestionsLoader

__all__ = [
    "CompetencyBasedEnricher",
    "CompetencyQuestionsLoader",
]
