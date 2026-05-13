import re
import unicodedata

from dataclasses import dataclass


@dataclass(frozen=True)
class HeuristicConcept:
    """Schema for domain-specific heuristic concepts injected by projects."""

    concept_id: str
    label: str
    description: str
    keywords: tuple[str, ...]
    default_questions: tuple[str, ...]
    intent: str


# Framework default — empty. Projects pass their concepts to the extractor
# explicitly (via constructor) or through the Box at job runtime.
HEURISTIC_CONCEPTS: tuple[HeuristicConcept, ...] = ()
from app.core.text_utils import slugify
from app.features.extract_semantic_requirements.schemas import (
    SemanticNeedAmbiguity,
    SemanticNeedCondition,
    SemanticNeedEntity,
    SemanticNeedRelation,
    SemanticRequirementConcept,
    SemanticRequirementQuestion,
)


class SemanticRequirementsExtractor:
    MAX_EXPLICIT_QUESTIONS = 18
    MAX_QUESTION_LENGTH = 220

    def __init__(
        self,
        heuristic_concepts: tuple[HeuristicConcept, ...] = (),
        *,
        case_corpus_label: str = "Case corpus",
        case_customer_label: str | None = None,
    ) -> None:
        """Domain heuristics + display labels are injected by the caller.

        The framework is case-agnostic — projects pass their own concepts
        and labels via constructor or via the pipeline Box.
        """
        self.heuristic_concepts = heuristic_concepts
        self.case_corpus_label = case_corpus_label
        self.case_customer_label = case_customer_label

    def extract(
        self,
        session_text: str,
        contract_models: list[dict],
        formal_context: dict | None = None,
        clarification_commitments: list[dict] | None = None,
    ) -> tuple[
        list[SemanticRequirementConcept],
        list[SemanticRequirementQuestion],
        list[SemanticNeedEntity],
        list[SemanticNeedRelation],
        list[SemanticNeedCondition],
        list[SemanticNeedAmbiguity],
        list[str],
        list[str],
        list[str],
    ]:
        clarification_commitments = clarification_commitments or []
        formal_context = formal_context or {}
        contract_text = "\n".join(contract.get("raw_text_preview", "") for contract in contract_models)
        formal_context_text = self._flatten_formal_context_text(formal_context)
        session_text_lower = self._normalize_text(session_text)
        contract_text_lower = self._normalize_text(contract_text)
        formal_context_lower = self._normalize_text(formal_context_text)
        combined_text_lower = self._normalize_text(
            "\n".join([session_text, contract_text, formal_context_text])
        )

        concepts: list[SemanticRequirementConcept] = []
        questions: list[SemanticRequirementQuestion] = []
        entities: list[SemanticNeedEntity] = []
        relations: list[SemanticNeedRelation] = []
        conditions: list[SemanticNeedCondition] = []
        ambiguities: list[SemanticNeedAmbiguity] = []

        generic_notes = [
            "A etapa de requisitos agora recebe o user need, os contratos e o contexto formal ja gerado.",
            "As perguntas sao ligadas a condicoes avaliaveis; perguntas sem alvo seguro viram ambiguidade em vez de serem encaixadas a forca.",
        ]
        case_specific_notes = [
            "Heuristicas de dominio injetadas pelo projeto sao usadas como vocabulario, nao como prova conclusiva.",
        ]
        heuristic_notes = [
            "Heuristicas permanecem como fallback/hotspot, mas a origem dos conceitos agora distingue user need, contratos e artefatos formais.",
        ]
        if formal_context.get("summary", {}).get("has_base_ontology"):
            generic_notes.append("A ontologia base foi anexada como contexto formal da extracao.")
        if formal_context.get("summary", {}).get("has_ontology_bootstrap"):
            generic_notes.append("O bootstrap ontologico congelado foi usado como vocabulario formal do caso.")
        if formal_context.get("summary", {}).get("has_ufo_projection"):
            generic_notes.append("A projecao UFO foi usada para apoiar entidades, relacoes e lacunas formais.")
        if clarification_commitments:
            heuristic_notes.append(
                "Compromissos de clarificacao da sessao foram aplicados durante o unpacking semantico."
            )

        explicit_questions = self._extract_explicit_questions(session_text)
        concept_lookup: dict[str, SemanticRequirementConcept] = {}

        contract_entity = SemanticNeedEntity(
            entity_id="entity_contract_corpus",
            label=self.case_corpus_label,
            entity_type="contract_corpus",
            source="system",
            confidence=1.0,
            qualifiers=["uploaded_case_scope"],
            mentions=["contratos enviados"],
        )
        entities.append(contract_entity)

        for concept in self.heuristic_concepts:
            session_matches = [
                keyword
                for keyword in concept.keywords
                if self._normalize_text(keyword) in session_text_lower
            ]
            contract_matches = [
                keyword
                for keyword in concept.keywords
                if self._normalize_text(keyword) in contract_text_lower
            ]
            formal_matches = [
                keyword
                for keyword in concept.keywords
                if self._normalize_text(keyword) in formal_context_lower
            ]
            matches = sorted(set(session_matches + contract_matches + formal_matches))
            if not matches:
                continue
            concept_source = self._choose_concept_source(
                session_matches=session_matches,
                contract_matches=contract_matches,
                formal_matches=formal_matches,
            )
            confidence = self._concept_confidence(
                session_matches=session_matches,
                contract_matches=contract_matches,
                formal_matches=formal_matches,
            )
            concept_lookup[concept.concept_id] = SemanticRequirementConcept(
                concept_id=concept.concept_id,
                label=concept.label,
                description=concept.description,
                source=concept_source,
                confidence=confidence,
            )
            entity_id = f"entity_{concept.concept_id}"
            entities.append(
                SemanticNeedEntity(
                    entity_id=entity_id,
                    label=concept.label,
                    entity_type="semantic_target",
                    source=concept_source,
                    confidence=confidence,
                    qualifiers=self._infer_qualifiers(session_text, concept.keywords),
                    mentions=sorted(set(matches)),
                )
            )
            relations.append(
                SemanticNeedRelation(
                    relation_id=f"rel_contract_to_{concept.concept_id}",
                    relation_type="may_involve",
                    source_entity_id=contract_entity.entity_id,
                    target_entity_id=entity_id,
                    source=concept_source,
                    confidence=confidence,
                    rationale=f"A necessidade ou as fontes enviadas mencionam indicadores de {concept.label.lower()}.",
                )
            )
            condition = self._build_condition_for_concept(
                concept.concept_id,
                concept.label,
                entity_id,
                source=concept_source,
            )
            conditions.append(condition)
            for default_question in concept.default_questions:
                questions.append(
                    SemanticRequirementQuestion(
                        question_id=f"q_{slugify(default_question)}",
                        question=default_question,
                        intent=concept.intent,
                        source=concept_source,
                        target_concepts=[concept.concept_id],
                        target_entity_ids=[entity_id],
                        target_relation_ids=[f"rel_contract_to_{concept.concept_id}"],
                        target_condition_ids=[condition.condition_id],
                    )
                )

        if self.case_customer_label and self._mentions_contract_relationship(
            session_text, combined_text_lower
        ):
            provider_entity = SemanticNeedEntity(
                entity_id="entity_provider",
                label="Prestador de serviço ou contratado",
                entity_type="party",
                source="semantic_requirements",
                confidence=0.72,
                qualifiers=["counterparty"],
                mentions=["contratado", "prestador", "fornecedor"],
            )
            customer_slug = self.case_customer_label.lower().replace(" ", "_")
            customer_entity = SemanticNeedEntity(
                entity_id=f"entity_customer_{customer_slug}",
                label=self.case_customer_label,
                entity_type="organization",
                source="semantic_requirements",
                confidence=0.9,
                qualifiers=["contracting_authority"],
                mentions=[self.case_customer_label.lower()],
            )
            entities.extend([provider_entity, customer_entity])
            relations.append(
                SemanticNeedRelation(
                    relation_id=f"rel_provider_serves_{customer_slug}",
                    relation_type="provides_service_to",
                    source_entity_id=provider_entity.entity_id,
                    target_entity_id=customer_entity.entity_id,
                    source="semantic_requirements",
                    confidence=0.74,
                    rationale=(
                        f"O caso de {self.case_customer_label} pressupõe um prestador, "
                        f"contratado ou fornecedor entregando serviços ou bens a {self.case_customer_label}."
                    ),
                )
            )

        for question in explicit_questions:
            linked_entity_ids, linked_relation_ids, linked_condition_ids = self._link_question_to_unpacking(
                question=question,
                entities=entities,
                relations=relations,
                conditions=conditions,
                concepts=list(concept_lookup.values()),
            )
            questions.append(
                SemanticRequirementQuestion(
                    question_id=f"q_{slugify(question)}",
                    question=question,
                    intent=self._infer_intent(question),
                    source="user_information_needs",
                    target_concepts=self._concepts_from_conditions(linked_condition_ids, conditions),
                    target_entity_ids=linked_entity_ids,
                    target_relation_ids=linked_relation_ids,
                    target_condition_ids=linked_condition_ids,
                )
            )

        ambiguities.extend(
            self._detect_ambiguities(
                session_text,
                questions,
                entities,
                conditions,
                clarification_commitments,
            )
        )
        self._apply_clarification_commitments(
            clarification_commitments=clarification_commitments,
            entities=entities,
            relations=relations,
            conditions=conditions,
            questions=questions,
        )

        questions = self._deduplicate_questions(questions)
        concepts = self._deduplicate_concepts(list(concept_lookup.values()))
        entities = self._deduplicate_entities(entities)
        relations = self._deduplicate_relations(relations)
        conditions = self._deduplicate_conditions(conditions)
        ambiguities = self._deduplicate_ambiguities(ambiguities)

        return (
            concepts,
            questions,
            entities,
            relations,
            conditions,
            ambiguities,
            generic_notes,
            case_specific_notes,
            heuristic_notes,
        )

    def _flatten_formal_context_text(self, formal_context: dict) -> str:
        text_parts: list[str] = []
        base_ontology = formal_context.get("base_ontology", {})
        if base_ontology.get("content"):
            text_parts.append(str(base_ontology["content"]))
        bootstrap = formal_context.get("ontology_bootstrap", {})
        if bootstrap.get("prolog_content"):
            text_parts.append(str(bootstrap["prolog_content"]))
        if bootstrap.get("payload"):
            text_parts.append(str(bootstrap["payload"]))
        ufo_projection = formal_context.get("ufo_projection", {})
        if ufo_projection.get("prolog_content"):
            text_parts.append(str(ufo_projection["prolog_content"]))
        for entity in ufo_projection.get("entities", []):
            text_parts.append(str(entity))
        for relation in ufo_projection.get("relations", []):
            text_parts.append(str(relation))
        for contract_prolog in formal_context.get("contract_prologs", []):
            text_parts.append(str(contract_prolog.get("content", "")))
        return "\n".join(text_parts)

    def _choose_concept_source(
        self,
        *,
        session_matches: list[str],
        contract_matches: list[str],
        formal_matches: list[str],
    ) -> str:
        if session_matches and formal_matches:
            return "user_need_and_formal_context"
        if session_matches:
            return "user_information_needs"
        if formal_matches:
            return "formal_artifacts"
        if contract_matches:
            return "contract_corpus"
        return "domain_hotspot_fallback"

    def _concept_confidence(
        self,
        *,
        session_matches: list[str],
        contract_matches: list[str],
        formal_matches: list[str],
    ) -> float:
        score = 0.45
        if session_matches:
            score += 0.22
        if formal_matches:
            score += 0.2
        if contract_matches:
            score += 0.12
        score += min(0.12, 0.02 * len(set(session_matches + contract_matches + formal_matches)))
        return round(min(0.98, score), 2)

    def _build_condition_for_concept(
        self,
        concept_id: str,
        label: str,
        entity_id: str,
        source: str = "semantic_requirements",
    ) -> SemanticNeedCondition:
        condition_map = {
            "sensitive_information": (
                "requires_sensitive_information_evidence",
                "present",
                "Ao menos uma fato ou evidência deve indicar tratamento de informação confidencial, pessoal ou restrita.",
                "A evidência deve mencionar confidencialidade, sigilo, dados pessoais ou obrigações de LGPD.",
            ),
            "administrative_access": (
                "requires_privileged_access_evidence",
                "present",
                "Ao menos um artefato fundamentado deve indicar acesso privilegiado, administrativo ou elevado.",
                "A evidência deve mencionar administrador, acesso privilegiado, gestão de perfis ou poderes de controle de acesso.",
            ),
            "subcontracting": (
                "requires_subcontracting_rule",
                "present",
                "Ao menos um artefato fundamentado deve confirmar se subcontratação, cessão ou transferência de execução é permitida, proibida ou condicionada.",
                "A evidência deve mencionar subcontratação, cessão, transferência, sucessão ou termos equivalentes.",
            ),
            "audit_rights": (
                "requires_audit_right",
                "present",
                "Ao menos um artefato fundamentado deve indicar direitos de auditoria, inspeção, verificação ou fiscalização.",
                "A evidência deve mencionar auditoria, inspeção, fiscalização ou verificação pelo cliente.",
            ),
            "critical_process": (
                "requires_critical_process_support",
                "present",
                "Ao menos um artefato fundamentado deve mostrar suporte a sistemas principais, serviços críticos ou processos operacionais críticos.",
                "A evidência deve mencionar serviço crítico, serviço essencial, sistema principal, ambiente de produção ou suporte de missão crítica.",
            ),
        }
        predicate, expected_value, truth_requirement, evidence_requirement = condition_map.get(
            concept_id,
            (
                f"requires_{concept_id}",
                "present",
                f"Ao menos um artefato fundamentado deve confirmar a presença de {label.lower()}.",
                f"A evidência deve apoiar explicitamente {label.lower()}.",
            ),
        )
        return SemanticNeedCondition(
            condition_id=f"condition_{concept_id}",
            label=f"Condição de necessidade para {label.lower()}",
            condition_kind="formal_truth_requirement" if "formal" in source else "truth_requirement",
            subject_entity_ids=[entity_id],
            predicate=predicate,
            expected_value=expected_value,
            source=source,
            truth_requirement=truth_requirement,
            evidence_requirement=evidence_requirement,
            confidence=0.8,
            related_concept_ids=[concept_id],
        )

    def _extract_explicit_questions(self, session_text: str) -> list[str]:
        questions: list[str] = []
        seen: set[str] = set()

        def add_question(candidate: str) -> None:
            normalized = re.sub(r"\s+", " ", candidate).strip(" -:\t")
            if not normalized:
                return
            if not normalized.endswith("?"):
                normalized = f"{normalized}?"
            if len(normalized) > self.MAX_QUESTION_LENGTH:
                return
            lowered = normalized.lower()
            normalized_for_filter = self._normalize_text(normalized)
            if normalized_for_filter in {
                "categoria de servico por que e critico?",
                "pergunta sim?",
                "criterio condicao?",
            }:
                return
            if lowered in seen:
                return
            if len(normalized.split()) < 4:
                return
            if ":" in normalized and normalized.count("?") == 1 and len(normalized.split()) > 20:
                return
            seen.add(lowered)
            questions.append(normalized)

        for raw_line in session_text.splitlines():
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                continue
            line = re.sub(r"^[\-\u2022\*\d\.\)\(]+\s*", "", line)
            if "?" not in line:
                continue
            for chunk in line.split("?"):
                chunk = chunk.strip(" -:\t")
                if not chunk:
                    continue
                add_question(chunk)
                if len(questions) >= self.MAX_EXPLICIT_QUESTIONS:
                    return questions

        if questions:
            return questions

        # Fallback questions come from project-supplied heuristic concepts'
        # ``default_questions``. With no heuristics, no fallback is emitted —
        # the framework remains case-agnostic.
        for concept in self.heuristic_concepts:
            for candidate in concept.default_questions:
                add_question(candidate)
                if len(questions) >= self.MAX_EXPLICIT_QUESTIONS:
                    return questions
        return questions[: self.MAX_EXPLICIT_QUESTIONS]

    def _concepts_from_conditions(
        self,
        condition_ids: list[str],
        conditions: list[SemanticNeedCondition],
    ) -> list[str]:
        conditions_by_id = {condition.condition_id: condition for condition in conditions}
        concept_ids: list[str] = []
        for condition_id in condition_ids:
            condition = conditions_by_id.get(condition_id)
            if condition is None:
                continue
            for concept_id in condition.related_concept_ids:
                if concept_id not in concept_ids:
                    concept_ids.append(concept_id)
        return concept_ids

    def _infer_qualifiers(self, session_text: str, keywords: tuple[str, ...]) -> list[str]:
        lowered = self._normalize_text(session_text)
        qualifiers: list[str] = []
        for keyword in keywords:
            normalized_keyword = self._normalize_text(keyword)
            if normalized_keyword in lowered and normalized_keyword not in qualifiers:
                qualifiers.append(normalized_keyword)
        return qualifiers[:6]

    def _mentions_contract_relationship(self, session_text: str, combined_text_lower: str) -> bool:
        lowered = self._normalize_text(session_text)
        return any(
            token in lowered or token in combined_text_lower
            for token in (
                "contract",
                "contractor",
                "service",
                "provider",
                "supplier",
                "contrato",
                "contratacao",
                "prestador",
                "fornecedor",
                "servico",
            )
        )

    def _link_question_to_unpacking(
        self,
        *,
        question: str,
        entities: list[SemanticNeedEntity],
        relations: list[SemanticNeedRelation],
        conditions: list[SemanticNeedCondition],
        concepts: list[SemanticRequirementConcept],
    ) -> tuple[list[str], list[str], list[str]]:
        lowered = self._normalize_text(question)
        entity_ids = [
            entity.entity_id
            for entity in entities
            if any(
                self._normalize_text(mention) in lowered
                for mention in ([entity.label] + entity.mentions + entity.qualifiers)
                if mention
            )
        ]
        if not entity_ids:
            entity_ids = self._link_question_by_concept_terms(
                question=question,
                entities=entities,
                concepts=concepts,
            )
        relation_ids = [
            relation.relation_id
            for relation in relations
            if relation.source_entity_id in entity_ids or relation.target_entity_id in entity_ids
        ]
        condition_ids = [
            condition.condition_id
            for condition in conditions
            if any(entity_id in condition.subject_entity_ids for entity_id in entity_ids)
        ]
        return entity_ids[:4], relation_ids[:4], condition_ids[:4]

    def _link_question_by_concept_terms(
        self,
        *,
        question: str,
        entities: list[SemanticNeedEntity],
        concepts: list[SemanticRequirementConcept],
    ) -> list[str]:
        lowered = self._normalize_text(question)
        semantic_targets = {
            entity.entity_id: entity
            for entity in entities
            if entity.entity_type == "semantic_target"
        }
        entity_ids: list[str] = []
        for concept in concepts:
            terms = self._concept_terms(concept)
            if not any(term in lowered for term in terms if len(term) >= 4):
                continue
            entity_id = f"entity_{concept.concept_id}"
            if entity_id in semantic_targets and entity_id not in entity_ids:
                entity_ids.append(entity_id)
        return entity_ids

    def _concept_terms(self, concept: SemanticRequirementConcept) -> list[str]:
        heuristic = next(
            (item for item in self.heuristic_concepts if item.concept_id == concept.concept_id),
            None,
        )
        core_values = [
            concept.concept_id.replace("_", " "),
            concept.label,
        ]
        descriptive_values = [concept.description]
        if heuristic is not None:
            core_values.extend(heuristic.keywords)
            descriptive_values.extend(heuristic.default_questions)
        normalized_terms: list[str] = []
        for value in core_values:
            normalized = " ".join(self._normalize_text(str(value)).split()).strip()
            if len(normalized) < 4:
                continue
            if normalized not in normalized_terms:
                normalized_terms.append(normalized)
            for token in normalized.split():
                if len(token) >= 8 and token not in normalized_terms:
                    normalized_terms.append(token)
        for value in descriptive_values:
            normalized = " ".join(self._normalize_text(str(value)).split()).strip()
            if len(normalized) >= 8 and normalized not in normalized_terms:
                normalized_terms.append(normalized)
        return normalized_terms

    def _infer_intent(self, question: str) -> str:
        lowered = self._normalize_text(question)
        if any(
            token in lowered
            for token in (
                "critical",
                "risk",
                "sensitive",
                "lgpd",
                "access",
                "criticidade",
                "risco",
                "sensivel",
                "sigilo",
                "confidencial",
                "acesso",
                "seguranca",
                "segurança",
                "dados pessoais",
            )
        ):
            return "information_security"
        if any(token in lowered for token in ("payment", "price", "guarantee", "penalty", "pagamento", "preco", "preço", "garantia", "multa")):
            return "contractual_control"
        return "case_assessment"

    def _detect_ambiguities(
        self,
        session_text: str,
        questions: list[SemanticRequirementQuestion],
        entities: list[SemanticNeedEntity],
        conditions: list[SemanticNeedCondition],
        clarification_commitments: list[dict],
    ) -> list[SemanticNeedAmbiguity]:
        ambiguities: list[SemanticNeedAmbiguity] = []
        lowered = self._normalize_text(session_text)
        resolved_questions = {str(item.get("question", "")).strip() for item in clarification_commitments}
        unmapped_questions = [
            question
            for question in questions
            if question.source == "user_information_needs" and not question.target_condition_ids
        ]
        if (
            "criticality" in lowered
            or "critical" in lowered
            or "criticidade" in lowered
            or "critico" in lowered
        ):
            if (
                "O que deve contar como criticidade neste caso?" not in resolved_questions
                and not any(condition.predicate == "requires_critical_process_support" for condition in conditions)
            ):
                ambiguities.append(
                    SemanticNeedAmbiguity(
                        ambiguity_id="ambiguity_criticality_scope",
                        category="threshold_ambiguity",
                        question="O que deve contar como criticidade neste caso?",
                        why_ambiguous="A necessidade menciona criticidade, mas o modelo ainda nao fechou se isso significa dados sensiveis, acesso privilegiado, suporte a processo critico ou uma combinacao desses fatores.",
                        options=[
                            "Tratar criticidade como suporte a processo critico.",
                            "Tratar criticidade como acesso privilegiado ou administrativo.",
                            "Tratar criticidade como combinacao de indicadores de risco.",
                        ],
                        recommended_option="Tratar criticidade como combinacao de indicadores de risco.",
                        needs_user_input=True,
                    )
                )
        if (
            "A quais conceitos, entidades ou obrigacoes contratuais estas perguntas devem ser ligadas?" not in resolved_questions
            and unmapped_questions
        ):
            examples = "; ".join(question.question for question in unmapped_questions[:3])
            ambiguities.append(
                SemanticNeedAmbiguity(
                    ambiguity_id="ambiguity_missing_targets",
                    category="intent_ambiguity",
                    question="A quais conceitos, entidades ou obrigacoes contratuais estas perguntas devem ser ligadas?",
                    why_ambiguous=(
                        "O modelo nao conseguiu mapear com seguranca uma ou mais perguntas para condicoes formais. "
                        f"Perguntas afetadas: {examples}"
                    ),
                    options=[
                        "Ligar somente a clausulas contratuais diretamente evidenciadas.",
                        "Ligar a partes, deveres, permissoes e direitos quando houver suporte UFO.",
                        "Perguntar ao usuario antes de fechar o grounding.",
                    ],
                    recommended_option="Perguntar ao usuario antes de fechar o grounding.",
                    needs_user_input=True,
                )
            )
        if (
            "A necessidade deve ser aterrada como uma decisao combinada ou como varias checagens separadas?" not in resolved_questions
            and ("or" in lowered or " ou " in lowered)
            and len(questions) <= 1
        ):
            ambiguities.append(
                SemanticNeedAmbiguity(
                    ambiguity_id="ambiguity_disjunctive_need",
                    category="intent_ambiguity",
                    question="A necessidade deve ser aterrada como uma decisao combinada ou como varias checagens separadas?",
                    why_ambiguous="A necessidade contem linguagem disjuntiva que pode representar varias perguntas avaliaveis.",
                    options=[
                        "Tratar como uma decisao combinada.",
                        "Separar em varias checagens independentes.",
                    ],
                    recommended_option="Separar em varias checagens independentes.",
                    needs_user_input=False,
                )
            )
        return ambiguities

    def _apply_clarification_commitments(
        self,
        *,
        clarification_commitments: list[dict],
        entities: list[SemanticNeedEntity],
        relations: list[SemanticNeedRelation],
        conditions: list[SemanticNeedCondition],
        questions: list[SemanticRequirementQuestion],
    ) -> None:
        if not clarification_commitments:
            return
        selected_options = {
            str(item.get("question", "")).strip(): str(item.get("selected_option", "")).strip().lower()
            for item in clarification_commitments
        }
        criticality_choice = selected_options.get(
            "O que deve contar como criticidade neste caso?"
        ) or selected_options.get("What should count as criticality in this case?")
        if criticality_choice and ("combination" in criticality_choice or "combinacao" in criticality_choice):
            entity = SemanticNeedEntity(
                entity_id="entity_combined_criticality",
                label="Avaliacao combinada de criticidade",
                entity_type="semantic_target",
                source="clarification_commitment",
                confidence=0.92,
                qualifiers=["clarified_by_user"],
                mentions=["criticidade combinada"],
            )
            entities.append(entity)
            conditions.append(
                SemanticNeedCondition(
                    condition_id="condition_combined_criticality",
                    label="Condicao de necessidade para criticidade combinada",
                    condition_kind="clarified_truth_requirement",
                    subject_entity_ids=[entity.entity_id],
                    predicate="requires_combined_risk_indicators",
                    expected_value="present",
                    source="clarification_commitment",
                    truth_requirement="A criticidade deve ser aterrada como combinacao de indicadores de risco, nao como um sinal isolado.",
                    evidence_requirement="A evidencia deve apoiar conjuntamente processo critico, acesso privilegiado, informacao sensivel ou indicadores equivalentes.",
                    confidence=0.92,
                    related_concept_ids=["critical_process", "administrative_access", "sensitive_information"],
                )
            )
        split_choice = selected_options.get(
            "A necessidade deve ser aterrada como uma decisao combinada ou como varias checagens separadas?"
        ) or selected_options.get(
            "Should the need be grounded as one combined decision or as multiple separate checks?"
        )
        if split_choice and ("multiple" in split_choice or "varias" in split_choice):
            for question in questions:
                if question.source == "user_information_needs":
                    question.target_condition_ids = list(dict.fromkeys(question.target_condition_ids))

    def _deduplicate_questions(
        self,
        questions: list[SemanticRequirementQuestion],
    ) -> list[SemanticRequirementQuestion]:
        unique: dict[str, SemanticRequirementQuestion] = {}
        for question in questions:
            unique[question.question.lower()] = question
        return list(unique.values())

    def _deduplicate_concepts(
        self,
        concepts: list[SemanticRequirementConcept],
    ) -> list[SemanticRequirementConcept]:
        unique: dict[str, SemanticRequirementConcept] = {}
        for concept in concepts:
            unique[concept.concept_id] = concept
        return list(unique.values())

    def _deduplicate_entities(self, entities: list[SemanticNeedEntity]) -> list[SemanticNeedEntity]:
        unique: dict[str, SemanticNeedEntity] = {}
        for entity in entities:
            if entity.entity_id not in unique:
                unique[entity.entity_id] = entity
                continue
            current = unique[entity.entity_id]
            unique[entity.entity_id] = current.model_copy(
                update={
                    "qualifiers": sorted(set(current.qualifiers + entity.qualifiers)),
                    "mentions": sorted(set(current.mentions + entity.mentions)),
                    "confidence": max(current.confidence, entity.confidence),
                }
            )
        return list(unique.values())

    def _deduplicate_relations(self, relations: list[SemanticNeedRelation]) -> list[SemanticNeedRelation]:
        unique: dict[str, SemanticNeedRelation] = {}
        for relation in relations:
            key = f"{relation.relation_type}:{relation.source_entity_id}:{relation.target_entity_id}"
            unique[key] = relation
        return list(unique.values())

    def _deduplicate_conditions(self, conditions: list[SemanticNeedCondition]) -> list[SemanticNeedCondition]:
        unique: dict[str, SemanticNeedCondition] = {}
        for condition in conditions:
            unique[condition.condition_id] = condition
        return list(unique.values())

    def _deduplicate_ambiguities(self, ambiguities: list[SemanticNeedAmbiguity]) -> list[SemanticNeedAmbiguity]:
        unique: dict[str, SemanticNeedAmbiguity] = {}
        for ambiguity in ambiguities:
            unique[ambiguity.ambiguity_id] = ambiguity
        return list(unique.values())

    def _normalize_text(self, value: str) -> str:
        normalized_value = unicodedata.normalize("NFKD", value)
        ascii_like = "".join(character for character in normalized_value if not unicodedata.combining(character))
        return ascii_like.lower()
