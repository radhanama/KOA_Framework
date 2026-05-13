from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class HeuristicConcept:
    """Schema for domain-specific heuristic concepts injected by projects.

    The framework defines the shape; projects construct instances with their
    own keywords/labels and pass them via constructor or the pipeline Box.
    """

    concept_id: str
    label: str
    description: str
    keywords: tuple[str, ...]
    default_questions: tuple[str, ...]
    intent: str


def normalize_text(value: str) -> str:
    normalized_value = unicodedata.normalize("NFKD", value)
    ascii_like = "".join(
        character for character in normalized_value if not unicodedata.combining(character)
    )
    return ascii_like.lower()


def extract_explicit_questions(
    text: str,
    max_questions: int = 24,
    fallback_concepts: tuple[HeuristicConcept, ...] = (),
) -> list[str]:
    """Pull explicit ``?``-terminated questions; if none, fall back to a
    project-supplied concepts list (defaults to empty → no fallback)."""
    questions: list[str] = []
    seen: set[str] = set()

    def add_question(candidate: str) -> None:
        normalized = re.sub(r"\s+", " ", candidate).strip(" -:\t")
        if not normalized:
            return
        normalized = normalized.rstrip("?").strip()
        if not normalized:
            return
        key = normalize_text(normalized)
        if key in seen:
            return
        seen.add(key)
        questions.append(f"{normalized}?")

    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line or "?" not in line:
            continue
        for chunk in line.split("?"):
            chunk = chunk.strip(" -:\t")
            if not chunk:
                continue
            add_question(chunk)
            if len(questions) >= max_questions:
                return questions

    if questions:
        return questions

    for concept in fallback_concepts:
        if not concept.default_questions:
            continue
        add_question(concept.default_questions[0])
        if len(questions) >= max_questions:
            break
    return questions


def extract_information_items(
    text: str,
    explicit_questions: list[str],
    max_items: int = 12,
) -> list[str]:
    items: list[str] = []
    seen: set[str] = {normalize_text(question).strip(" ?") for question in explicit_questions}

    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        line = re.sub(r"^[\-•\*\d\.\)\(]+\s*", "", line)
        if not line or "?" in line:
            continue
        key = normalize_text(line).strip(" .;:")
        if key in seen:
            continue
        seen.add(key)
        items.append(line.rstrip("."))
        if len(items) >= max_items:
            return items

    if items:
        return items

    sentence_candidates = re.split(r"(?<=[\.;])\s+", text)
    for sentence in sentence_candidates:
        cleaned = re.sub(r"\s+", " ", sentence).strip(" .;:\t")
        if not cleaned or "?" in cleaned:
            continue
        key = normalize_text(cleaned)
        if key in seen:
            continue
        seen.add(key)
        items.append(cleaned)
        if len(items) >= max_items:
            break
    return items


def build_focus_concepts(
    text: str,
    candidate_concepts: tuple[HeuristicConcept, ...] = (),
) -> list[HeuristicConcept]:
    """Filter ``candidate_concepts`` to those whose keywords appear in ``text``.

    Projects supply the candidates (e.g. case heuristics from the Box); the
    framework just performs the matching.
    """
    lowered = normalize_text(text)
    matched: list[HeuristicConcept] = []
    for concept in candidate_concepts:
        if any(normalize_text(keyword) in lowered for keyword in concept.keywords):
            matched.append(concept)
    return matched


def question_to_concepts(question: str, concepts: list[HeuristicConcept]) -> list[HeuristicConcept]:
    lowered = normalize_text(question)
    matches = [
        concept
        for concept in concepts
        if any(normalize_text(keyword) in lowered for keyword in concept.keywords)
    ]
    return matches or concepts[:1]


def build_primary_decision_goal(text: str) -> str:
    """Best-effort generic goal statement based on free-text tokens.

    Projects with case-specific phrasing override by setting the goal on the
    Box (``box.artifacts['primary_decision_goal']``) before this helper runs.
    """
    lowered = normalize_text(text)
    if any(token in lowered for token in ("criticidade", "criticality", "classificacao", "classificar", "matriz")):
        return "Classificar o caso em alternativas explicitas e justificar a escolha."
    if any(token in lowered for token in ("risco", "risk", "avaliacao", "assessment")):
        return "Avaliar o caso com criterios semanticos explicitos e evidencias rastreaveis."
    return "Construir uma decisao justificavel a partir das fontes do caso e do user need."


# Generic condition spec — a default that doesn't bake in any case vocabulary.
# Projects layer their own (concept_id → (condition_id, evidence_kind, primary
# requirement, fallback rationale)) mapping and pass it via the parameter.
def build_condition_spec(
    concept_id: str,
    label: str,
    condition_map: dict[str, tuple[str, str, str, str]] | None = None,
) -> tuple[str, str, str, str]:
    """Return (condition_id, evidence_kind, primary_requirement, rationale).

    ``condition_map`` is project-supplied. When omitted the framework falls
    back to a generic template built from ``concept_id``/``label``.
    """
    if condition_map and concept_id in condition_map:
        return condition_map[concept_id]
    return (
        f"requires_{concept_id}",
        "present",
        f"Pelo menos uma evidencia deve apoiar explicitamente {label.lower()}.",
        f"A prova deve ser especifica o bastante para demonstrar {label.lower()}.",
    )


def infer_question_intent(question: str) -> str:
    lowered = normalize_text(question)
    if any(token in lowered for token in ("quais", "which", "list", "lista")):
        return "list"
    if any(token in lowered for token in ("quanto", "how many", "quantos")):
        return "count"
    if any(token in lowered for token in ("por que", "why", "explique", "justifique")):
        return "explanation"
    return "assessment"
