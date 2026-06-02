from dataclasses import dataclass

from app.features.generate_semantic_bridge.schemas import (
    SemanticBridgeCondition,
    SemanticBridgeCriterion,
    SemanticBridgeMapping,
    SemanticBridgeSignature,
)


@dataclass(frozen=True)
class BridgeHeuristic:
    """Schema for case-specific bridge heuristics. Projects build instances
    of this type and inject them into ``SemanticRulesBuilder``.
    """
    concept_id: str
    topic_tags: tuple[str, ...]
    action_tags: tuple[str, ...]
    aliases: tuple[str, ...]


class SemanticRulesBuilder:
    """Builds semantic rules from criteria + case-injected bridge heuristics.

    Heuristics are passed via ``__init__`` (or empty by default) — the
    framework owns no case-specific knowledge.
    """

    # Generic stopwords — only language structure, NOT any domain vocabulary.
    # Projects can extend via ``box.artifacts['evidence_stopwords']``.
    GENERIC_EVIDENCE_TERMS: frozenset[str] = frozenset({
        # English structure
        "does", "which", "what", "should", "allow", "grant", "provide", "support",
        # Portuguese structure / connectors
        "para", "com", "sem", "por", "que", "como",
        "sera", "serao", "pode", "podem", "ter", "tera",
        "havera", "manter", "tratar", "algum", "alguma",
        "deve", "devem", "indicar", "confirmar",
        "envolve", "envolva", "pretende",
        # Evidence wrapping vocabulary used by the framework itself
        "evidence", "evidencia", "evidencias",
        "criterion", "framework", "case", "assessment", "question",
        "artefato", "artefatos", "fundamentado", "fundamentados",
    })

    # Condition-term vocabulary is case-specific and now comes from the Box
    # (``box.artifacts['condition_term_map']``). Default empty so the
    # framework owns no domain vocabulary.
    CONDITION_TERM_MAP: dict[str, list[str]] = {}

    def __init__(
        self,
        bridge_heuristics: tuple[BridgeHeuristic, ...] = (),
        *,
        condition_term_map: dict[str, list[str]] | None = None,
        extra_evidence_stopwords: frozenset[str] | set[str] | None = None,
        excluded_entity_ids: frozenset[str] | set[str] | None = None,
    ) -> None:
        self.bridge_heuristics = bridge_heuristics
        self.condition_term_map = dict(condition_term_map or self.CONDITION_TERM_MAP)
        base_stopwords = frozenset(self.GENERIC_EVIDENCE_TERMS)
        self.evidence_stopwords: frozenset[str] = (
            base_stopwords | frozenset(extra_evidence_stopwords)
            if extra_evidence_stopwords
            else base_stopwords
        )
        # Entity ids that should NOT contribute to "formal target" detection
        # (typically generic corpus/provider stand-ins). Projects override.
        self.excluded_entity_ids: frozenset[str] = frozenset(excluded_entity_ids or ())

    def build(
        self,
        criteria: list[SemanticBridgeCriterion],
        concepts: list[dict],
        entities: list[dict],
        relations: list[dict],
        conditions: list[dict],
        question_frames: list[dict],
    ) -> tuple[list[SemanticBridgeSignature], list[SemanticBridgeMapping], list[SemanticBridgeCondition]]:
        concept_ids = {concept["concept_id"] for concept in concepts}
        question_frames_by_id = {question["question_id"]: question for question in question_frames}
        conditions_by_id = {condition["condition_id"]: condition for condition in conditions}
        entities_by_id = {entity["entity_id"]: entity for entity in entities}
        relations_by_id = {relation["relation_id"]: relation for relation in relations}

        signatures: list[SemanticBridgeSignature] = []
        mappings: list[SemanticBridgeMapping] = []
        bridge_conditions: list[SemanticBridgeCondition] = []

        for criterion in criteria:
            topic_tags: list[str] = []
            action_tags: list[str] = []
            aliases: list[str] = []
            normalized_concepts = sorted(set(criterion.target_concepts))
            question = question_frames_by_id.get(criterion.question_id, {})
            question_terms = self._extract_question_terms(question.get("question", ""))
            has_formal_target = bool(
                criterion.target_concepts
                or criterion.required_condition_ids
                or [
                    entity_id
                    for entity_id in criterion.target_entity_ids
                    if entity_id.startswith("entity_") and entity_id not in self.excluded_entity_ids
                ]
            )
            for heuristic in self.bridge_heuristics:
                if heuristic.concept_id in criterion.target_concepts:
                    topic_tags.extend(heuristic.topic_tags)
                    action_tags.extend(heuristic.action_tags)
                    aliases.extend(heuristic.aliases)
            if has_formal_target:
                topic_tags.extend(question_terms)

            signatures.append(
                SemanticBridgeSignature(
                    criterion_id=criterion.criterion_id,
                    topic_tags=sorted(set(topic_tags)),
                    action_tags=sorted(set(action_tags)),
                    aliases=sorted(set(aliases)),
                    normalized_concepts=normalized_concepts,
                )
            )

            target_labels = [
                entities_by_id.get(entity_id, {}).get("label", entity_id)
                for entity_id in criterion.target_entity_ids
            ]
            relation_labels = [
                relations_by_id.get(relation_id, {}).get("relation_type", relation_id)
                for relation_id in criterion.target_relation_ids
            ]
            gap_notes = []
            if not criterion.required_condition_ids:
                gap_notes.append("Nenhuma condicao formal explicita foi anexada a este criterio.")
            if not criterion.target_concepts:
                gap_notes.append("Nenhum conceito alvo formal foi anexado a este criterio.")
            if not criterion.target_entity_ids:
                gap_notes.append("O criterio ainda nao tem mapeamento explicito para entidade alvo.")
            mappings.append(
                SemanticBridgeMapping(
                    mapping_id=f"mapping_{criterion.criterion_id}",
                    question_id=criterion.question_id,
                    source_fragment=question.get("question", criterion.label),
                    mapped_entity_ids=criterion.target_entity_ids,
                    mapped_relation_ids=criterion.target_relation_ids,
                    mapped_condition_ids=criterion.required_condition_ids,
                    unresolved_gaps=gap_notes,
                    rationale=(
                        f"The bridge aligns the question with entities {', '.join(target_labels) or 'none'} "
                        f"and relations {', '.join(relation_labels) or 'none'}."
                    ),
                )
            )

            for condition_id in criterion.required_condition_ids:
                condition = conditions_by_id.get(condition_id)
                if not condition:
                    continue
                evidence_terms = sorted(
                    {
                        *criterion.target_concepts,
                        *topic_tags,
                        *action_tags,
                        *aliases,
                        *question_terms,
                        *self._extract_question_terms(condition.get("truth_requirement", "")),
                        *self._extract_question_terms(condition.get("evidence_requirement", "")),
                        *self.condition_term_map.get(condition.get("predicate", ""), []),
                        *[
                            term
                            for term in (
                                condition.get("predicate", ""),
                                condition.get("expected_value", ""),
                                condition.get("label", ""),
                            )
                            if term
                        ],
                    }
                )
                bridge_conditions.append(
                    SemanticBridgeCondition(
                        condition_id=condition_id,
                        criterion_id=criterion.criterion_id,
                        label=condition.get("label", condition_id),
                        predicate=condition.get("predicate", ""),
                        expected_value=condition.get("expected_value", ""),
                        evaluation_rule=condition.get(
                            "truth_requirement",
                            "Match the required semantic condition against grounded evidence.",
                        ),
                        evidence_terms=[
                            term
                            for term in evidence_terms
                            if len(term) >= 4 and term.lower() not in self.evidence_stopwords
                        ][:20],
                    )
                )

        return signatures, mappings, bridge_conditions

    # Interrogative/scaffolding words from question templates (e.g.
    # "Quais métodos são usados em [área]?"). These are not content terms and
    # pollute the matching topic_tags with noise, so they are dropped.
    _QUESTION_STOPWORDS = frozenset({
        "quais", "qual", "quem", "onde", "quando", "como", "porque", "quanto",
        "quantos", "quantas", "usado", "usados", "usada", "usadas", "usam",
        "utiliza", "utilizam", "utilizado", "utilizados", "fazem", "faz",
        "tem", "ter", "sao", "são", "esta", "está", "estao", "estão",
        "what", "which", "who", "where", "when", "how", "does", "are", "the",
    })

    def _extract_question_terms(self, question_text: str) -> list[str]:
        normalized = (
            question_text.replace("/", " ")
            .replace("-", " ")
            .replace("?", " ")
            .replace("(", " ")
            .replace(")", " ")
            .lower()
        )
        terms: list[str] = []
        for token in normalized.split():
            token = token.strip()
            # Drop template placeholders like [área], [técnica], [domínio].
            if "[" in token or "]" in token:
                continue
            if (
                len(token) < 4
                or token in self.evidence_stopwords
                or token in self._QUESTION_STOPWORDS
            ):
                continue
            if token not in terms:
                terms.append(token)
        return terms[:12]
