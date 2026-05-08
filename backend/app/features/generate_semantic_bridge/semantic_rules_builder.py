from app.shared.cases.bndes.semantic_bridge_heuristics import BNDES_BRIDGE_HEURISTICS
from app.features.generate_semantic_bridge.schemas import (
    SemanticBridgeCondition,
    SemanticBridgeCriterion,
    SemanticBridgeMapping,
    SemanticBridgeSignature,
)


class SemanticRulesBuilder:
    GENERIC_EVIDENCE_TERMS = {
        "present",
        "criterion",
        "framework",
        "contract",
        "contracts",
        "service",
        "services",
        "information",
        "security",
        "bndes",
        "case",
        "assessment",
        "question",
        "does",
        "which",
        "what",
        "should",
        "allow",
        "grant",
        "provide",
        "support",
        "access",
        "data",
        "system",
        "resources",
        "contractual",
        "contract",
        "contracts",
        "servico",
        "servicos",
        "contrato",
        "contratos",
        "contratacao",
        "prestador",
        "banco",
        "bndes",
        "havera",
        "envolve",
        "parte",
        "partes",
        "direito",
        "recursos",
        "contratada",
        "contratado",
        "contratante",
        "obrigacoes",
        "obrigacao",
        "disposicoes",
        "finais",
        "manter",
        "tratar",
        "algum",
        "alguma",
        "para",
        "com",
        "sem",
        "por",
        "que",
        "como",
        "sera",
        "serao",
        "pode",
        "podem",
        "ter",
        "tera",
        "previsao",
        "contratual",
        "execucao",
        "prestado",
        "pretende",
        "envolva",
        "evidencia",
        "evidencias",
        "evidence",
        "deve",
        "devem",
        "indicar",
        "confirmar",
        "artefato",
        "artefatos",
        "fundamentado",
        "fundamentados",
    }
    CONDITION_TERM_MAP = {
        "requires_sensitive_information_evidence": [
            "confidentiality",
            "confidential",
            "personal data",
            "sensitive data",
            "lgpd",
            "sigilo",
            "confidencialidade",
            "dados pessoais",
            "dados sensiveis",
            "informacao sigilosa",
            "informacoes sigilosas",
        ],
        "requires_privileged_access_evidence": [
            "administrator",
            "administrative access",
            "privileged access",
            "vpn",
            "remote access",
            "credential",
            "acesso administrativo",
            "acesso privilegiado",
            "credencial",
            "perfil administrador",
            "acesso remoto",
        ],
        "requires_audit_right": [
            "audit",
            "inspection",
            "verification",
            "oversight",
            "fiscalizacao",
            "auditoria",
            "inspecao",
            "verificacao",
            "direito de auditoria",
        ],
        "requires_subcontracting_rule": [
            "subcontracting",
            "subcontractor",
            "assignment",
            "cession",
            "cessao",
            "subcontratacao",
            "subcontratar",
            "subcontratado",
            "transferencia",
        ],
        "requires_critical_process_support": [
            "critical service",
            "core system",
            "production environment",
            "continuity",
            "mission critical",
            "processo critico",
            "servico critico",
            "sistema principal",
            "ambiente de producao",
            "continuidade",
        ],
    }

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
                    if entity_id.startswith("entity_") and entity_id not in {"entity_bndes", "entity_contract_corpus", "entity_provider"}
                ]
            )
            for heuristic in BNDES_BRIDGE_HEURISTICS:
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
                        *self.CONDITION_TERM_MAP.get(condition.get("predicate", ""), []),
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
                            if len(term) >= 4 and term.lower() not in self.GENERIC_EVIDENCE_TERMS
                        ][:20],
                    )
                )

        return signatures, mappings, bridge_conditions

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
            if len(token) < 4 or token in self.GENERIC_EVIDENCE_TERMS:
                continue
            if token not in terms:
                terms.append(token)
        return terms[:12]
