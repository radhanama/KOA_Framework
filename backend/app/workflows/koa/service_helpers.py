from __future__ import annotations

import re
import unicodedata

from app.shared.cases.bndes.semantic_requirements_heuristics import (
    BNDES_HEURISTIC_CONCEPTS,
    HeuristicConcept,
)


def normalize_text(value: str) -> str:
    normalized_value = unicodedata.normalize("NFKD", value)
    ascii_like = "".join(
        character for character in normalized_value if not unicodedata.combining(character)
    )
    return ascii_like.lower()


def extract_explicit_questions(text: str, max_questions: int = 24) -> list[str]:
    questions: list[str] = []
    seen: set[str] = set()

    def add_question(candidate: str) -> None:
        normalized = re.sub(r"\s+", " ", candidate).strip(" -:\t")
        if not normalized:
            return
        if not normalized.endswith("?"):
            normalized = f"{normalized}?"
        if len(normalized.split()) < 4:
            return
        lowered = normalized.lower()
        if lowered in seen:
            return
        seen.add(lowered)
        questions.append(normalized)

    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line or "?" not in line:
            continue
        line = re.sub(r"^[\-\u2022\*\d\.\)\(]+\s*", "", line)
        for chunk in line.split("?"):
            chunk = chunk.strip(" -:\t")
            if not chunk:
                continue
            add_question(chunk)
            if len(questions) >= max_questions:
                return questions

    if questions:
        return questions

    fallback_candidates = [
        concept.default_questions[0]
        for concept in BNDES_HEURISTIC_CONCEPTS
        if concept.default_questions
    ]
    for candidate in fallback_candidates:
        add_question(candidate)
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
        line = re.sub(r"^[\-\u2022\*\d\.\)\(]+\s*", "", line)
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


def build_focus_concepts(text: str) -> list[HeuristicConcept]:
    lowered = normalize_text(text)
    matched: list[HeuristicConcept] = []
    for concept in BNDES_HEURISTIC_CONCEPTS:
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
    lowered = normalize_text(text)
    if any(token in lowered for token in ("criticidade", "criticality", "classificacao", "classificar", "matriz")):
        return "Classificar o caso contratual em alternativas explicitas de criticidade e justificar a escolha."
    if any(token in lowered for token in ("risco", "risk", "avaliacao", "assessment")):
        return "Avaliar o caso contratual com criterios semanticos explicitos e evidencias rastreaveis."
    return "Construir uma decisao justificavel a partir das fontes contratuais e do user need."


def build_condition_spec(
    concept_id: str,
    label: str,
) -> tuple[str, str, str, str]:
    mapping = {
        "sensitive_information": (
            "requires_sensitive_information_evidence",
            "present",
            "Pelo menos uma evidencia deve indicar dados pessoais, sigilo, confidencialidade ou informacao sensivel.",
            "A prova deve mencionar confidencialidade, sigilo, dados pessoais, LGPD ou termos equivalentes.",
        ),
        "administrative_access": (
            "requires_privileged_access_evidence",
            "present",
            "Pelo menos uma evidencia deve indicar acesso administrativo, privilegiado ou elevado a recursos de TI.",
            "A prova deve mencionar administrador, acesso privilegiado, perfil elevado, VPN administrativa ou poderes equivalentes.",
        ),
        "subcontracting": (
            "requires_subcontracting_rule",
            "present",
            "Pelo menos uma evidencia deve mostrar se subcontratacao, cessao ou transferencia de execucao e permitida, vedada ou condicionada.",
            "A prova deve mencionar subcontratacao, cessao, transferencia, sucessao ou clausulas equivalentes.",
        ),
        "audit_rights": (
            "requires_audit_right",
            "present",
            "Pelo menos uma evidencia deve indicar auditoria, fiscalizacao, inspecao ou verificacao pelo BNDES.",
            "A prova deve mencionar auditoria, fiscalizacao, inspecao, verificacao ou direito equivalente de controle.",
        ),
        "critical_process": (
            "requires_critical_process_support",
            "present",
            "Pelo menos uma evidencia deve indicar suporte a processo critico, sistema principal ou servico essencial.",
            "A prova deve mencionar servico critico, sistema principal, continuidade, producao ou dependencia operacional relevante.",
        ),
    }
    return mapping.get(
        concept_id,
        (
            f"requires_{concept_id}",
            "present",
            f"Pelo menos uma evidencia deve apoiar explicitamente {label.lower()}.",
            f"A prova deve ser especifica o bastante para demonstrar {label.lower()}.",
        ),
    )


def infer_question_intent(question: str) -> str:
    lowered = normalize_text(question)
    if any(
        token in lowered
        for token in (
            "critical",
            "criticidade",
            "risco",
            "risk",
            "sensivel",
            "sensitive",
            "sigilo",
            "confidencial",
            "acesso",
            "access",
            "lgpd",
            "dados pessoais",
        )
    ):
        return "information_security"
    if any(
        token in lowered
        for token in (
            "pagamento",
            "preco",
            "preco",
            "garantia",
            "multa",
            "payment",
            "price",
            "guarantee",
            "penalty",
        )
    ):
        return "contractual_control"
    return "case_assessment"
