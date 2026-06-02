from datetime import datetime, timezone
import re
import unicodedata

from app.core.io_utils import ensure_directory, read_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.generate_semantic_ground.schemas import (
    GenerateSemanticGroundJobResponse,
    SemanticGroundConditionAssessment,
    SemanticGroundGap,
    SemanticGroundLink,
)


def _readable_criterion(question: dict, criterion) -> str:
    """Human-readable criterion text for clarification prompts, with template
    placeholders like [área]/[técnica] stripped of their brackets."""
    text = str(question.get("question") or getattr(criterion, "label", "") or criterion.criterion_id).strip()
    text = re.sub(r"\[(.*?)\]", r"\1", text)   # [área] → área
    return text.rstrip("?").strip()


class GenerateSemanticGroundService:
    def __init__(self, domain_policy_service: DomainPolicyService) -> None:
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_ground")

    def get_job(self, job_id: str) -> GenerateSemanticGroundJobResponse | None:
        for filename in ("semantic_ground.json", "job.json"):
            job_file = self.jobs_dir / job_id / filename
            payload = read_json(job_file, default=None)
            if payload is None:
                continue
            try:
                return GenerateSemanticGroundJobResponse.model_validate(payload)
            except Exception:
                report_file = job_file.parent / "semantic_ground_report.json"
                report = read_json(report_file, default={})
                return GenerateSemanticGroundJobResponse(
                    job_id=payload.get("job_id", job_id),
                    status="completed",
                    session_id=report.get("session_id", payload.get("session_id", "")),
                    semantic_requirements_job_id=report.get("semantic_requirements_job_id", payload.get("semantic_requirements_job_id", "")),
                    semantic_bridge_job_id=report.get("semantic_bridge_job_id", payload.get("semantic_bridge_job_id", "")),
                    knowledge_base_id=report.get("knowledge_base_id", payload.get("knowledge_base_id", "")),
                    ontology_bootstrap_job_id=report.get("bootstrap_job_id", payload.get("bootstrap_job_id", "")),
                    ufo_projection_job_id=report.get("ufo_projection_job_id", payload.get("ufo_projection_job_id", "")),
                    created_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    artifact_directory=str(job_file.parent),
                    semantic_ground_path=str(job_file),
                    semantic_ground_prolog_path=str(job_file.parent / "semantic_ground.pl"),
                    semantic_ground_report_path=str(report_file),
                    link_count=len(payload.get("links", [])),
                    links=payload.get("links", []),
                    condition_assessments=payload.get("condition_assessments", []),
                    gaps=payload.get("gaps", []),
                    ambiguities=payload.get("ambiguities", []),
                    policy_snapshot=payload.get("policy_snapshot", {}),
                    closure_status=report.get("closure_status", "open"),
                    semantic_ground_report=report,
                    semantic_ground_prolog_content=(job_file.parent / "semantic_ground.pl").read_text(encoding="utf-8") if (job_file.parent / "semantic_ground.pl").exists() else "",
                    notes=payload.get("notes", []),
                )
        return None

    def assess_condition(
        self,
        *,
        criterion_id: str,
        bridge_condition,
        evidences: list,
        policy_snapshot,
    ) -> SemanticGroundConditionAssessment:
        matched_evidence_ids: list[str] = []
        matched_terms: list[str] = []
        lower_terms = [self._normalize_text(term) for term in bridge_condition.evidence_terms]
        negative_markers = (
            "not authorized",
            "without access",
            "except",
            "forbidden",
            "prohibited",
            "vedada",
            "vedado",
            "nao autorizado",
            "nao permite",
            "sem acesso",
            "exceto",
            "proibido",
            "proibida",
        )
        remote_markers = ("remote", "vpn", "administrator", "admin", "administrative", "remoto", "administrador", "administrativo")

        contradiction_found = False
        equivalence_used = False
        strongest_score = 0.0
        for evidence in evidences:
            haystack = self._normalize_text(
                f"{evidence.clause_title} {evidence.evidence_excerpt} {' '.join(evidence.matched_terms)}"
            )
            local_matches = [term for term in lower_terms if term and term in haystack]
            evidence_score = float(getattr(evidence, "matched_score", 0.0) or 0.0)
            evidence_profile = str(getattr(evidence, "match_profile", "heuristic"))
            if (
                not local_matches
                and "privileged_access" in bridge_condition.predicate
                and self._policy_option(policy_snapshot, "remote_admin_equivalence") != "not_equivalent"
                and any(marker in haystack for marker in remote_markers)
            ):
                local_matches = ["remote_admin_equivalence"]
                equivalence_used = True
                evidence_score = max(evidence_score, 2.8)
            if not local_matches:
                continue
            matched_evidence_ids.append(evidence.evidence_id)
            matched_terms.extend(local_matches)
            strongest_score = max(strongest_score, evidence_score)
            if (
                evidence_score >= 2.8
                and any(marker in haystack for marker in negative_markers)
                and bridge_condition.expected_value == "present"
                and evidence_profile != "weak_semantic_match"
            ):
                contradiction_found = True

        conflict_policy = self._policy_option(policy_snapshot, "conflict_resolution_priority")
        indirect_policy = self._policy_option(policy_snapshot, "indirect_evidence_inference")

        if contradiction_found and strongest_score >= 2.8:
            if conflict_policy == "prefer_supportive_evidence":
                status = "satisfied"
                explanation = (
                    "The condition found conflicting signals, but the current domain policy prefers supportive evidence when conflict remains unresolved."
                )
            elif conflict_policy == "prefer_restrictive_evidence":
                status = "missing"
                explanation = (
                    "The condition found conflicting signals, and the current domain policy prefers restrictive evidence until stronger support appears."
                )
            else:
                status = "conflicted"
                explanation = (
                    "The condition found strong supporting evidence, but the same evidence context also contained restrictive markers, so the issue remains semantically conflicted."
                )
        elif matched_evidence_ids and strongest_score >= 2.4:
            status = "satisfied"
            explanation = (
                "The condition found sufficiently specific supporting evidence in the knowledge base and can be grounded."
            )
            if equivalence_used:
                explanation = (
                    f"{explanation} A domain-policy equivalence was used via "
                    f"'{self._policy_option(policy_snapshot, 'remote_admin_equivalence')}'."
                )
        elif matched_evidence_ids:
            if indirect_policy == "allow_contextual_inference":
                status = "satisfied"
                explanation = (
                    "The condition found indirect but contextually relevant evidence, and the current domain policy allows contextual inference for this case."
                )
            else:
                status = "weak_match"
                explanation = (
                    "The knowledge base found only weak or generic evidence for this condition, so the framework cannot safely ground it yet."
                )
        else:
            status = "missing"
            explanation = "No evidence matched the semantic condition strongly enough to ground it yet."

        return SemanticGroundConditionAssessment(
            condition_id=bridge_condition.condition_id,
            criterion_id=criterion_id,
            predicate=bridge_condition.predicate,
            expected_value=bridge_condition.expected_value,
            status=status,
            assessment_basis=(
                "policy_equivalence"
                if equivalence_used
                else "policy_conflict_resolution"
                if contradiction_found and status == "satisfied" and conflict_policy == "prefer_supportive_evidence"
                else "semantic_match"
                if status == "satisfied"
                else "weak_semantic_match"
                if status == "weak_match"
                else "conflict_detection"
                if status == "conflicted"
                else "heuristic_match"
            ),
            matched_evidence_ids=matched_evidence_ids[:5],
            matched_terms=sorted(set(matched_terms))[:10],
            explanation=explanation,
            policy_item_key="remote_admin_equivalence" if equivalence_used else None,
        )

    def resolve_grounding_verdict(
        self,
        assessments: list[SemanticGroundConditionAssessment],
        *,
        evidence_count: int,
    ) -> str:
        if any(item.status == "conflicted" for item in assessments):
            return "contradictory"
        if assessments and all(item.status == "satisfied" for item in assessments):
            return "grounded"
        if any(item.status == "satisfied" for item in assessments):
            return "partially_grounded"
        if any(item.status == "weak_match" for item in assessments):
            return "underspecified"
        if evidence_count > 0:
            return "underspecified"
        return "ungrounded"

    def count_by_verdict(self, links: list[SemanticGroundLink]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for link in links:
            counts[link.grounding_verdict] = counts.get(link.grounding_verdict, 0) + 1
        return counts

    def count_gaps_by_type(self, gaps: list[SemanticGroundGap]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for gap in gaps:
            counts[gap.gap_type] = counts.get(gap.gap_type, 0) + 1
        return counts

    def resolve_closure_status(self, policy_snapshot, criterion_gaps: list[SemanticGroundGap]) -> str:
        if not criterion_gaps:
            return "closed_with_commitment" if policy_snapshot.commitments_applied > 0 else "closed"
        return "open_gap"

    def resolve_job_closure_status(self, links: list[SemanticGroundLink]) -> str:
        if any(link.closure_status == "open_gap" for link in links):
            return "open_gap"
        if any(link.closure_status == "closed_with_commitment" for link in links):
            return "closed_with_commitment"
        return "closed"

    def _policy_option(self, policy_snapshot, policy_key: str) -> str | None:
        item = self.domain_policy_service.get_item(policy_snapshot, policy_key)
        return item.selected_option if item else None

    def build_gaps_for_criterion(
        self,
        *,
        criterion,
        question: dict,
        conditions_by_id: dict[str, dict],
        assessments: list[SemanticGroundConditionAssessment],
        evidences: list,
        policy_snapshot,
    ) -> list[SemanticGroundGap]:
        gaps: list[SemanticGroundGap] = []
        lowered_question = str(question.get("question", criterion.label)).lower()
        criticality_question = "criticality" in lowered_question or "criticidade" in lowered_question
        if criticality_question and not any(item.status == "satisfied" for item in assessments):
            threshold_item = self.domain_policy_service.get_item(policy_snapshot, "criticality_high_threshold")
            if threshold_item is not None:
                gaps.append(
                    SemanticGroundGap(
                        gap_id=f"gap:{criterion.criterion_id}:criticality_threshold",
                        criterion_id=criterion.criterion_id,
                        gap_type="threshold_gap",
                        severity="high",
                        description="A classificação final depende de como o framework define alta criticidade cibernética.",
                        why_it_blocks_closure="Sem uma política explícita de threshold, o framework não consegue fechar a classificação final com confiança semântica plena.",
                        policy_key=threshold_item.policy_key,
                        suggested_question="Neste caso, o que deve contar como alta criticidade cibernética?",
                        suggested_options=threshold_item.allowed_options,
                        recommended_option=threshold_item.selected_option,
                        expected_after_state="A camada de grounding poderá classificar contratos usando um threshold explícito de alta criticidade.",
                        affected_stages=["semantic_ground", "epistemic_clarification_cycle", "answers", "qna"],
                    )
                )

        if any(item.status == "conflicted" for item in assessments):
            conflict_item = self.domain_policy_service.get_item(policy_snapshot, "conflict_resolution_priority")
            if conflict_item is not None:
                gaps.append(
                    SemanticGroundGap(
                        gap_id=f"gap:{criterion.criterion_id}:conflict_resolution",
                        criterion_id=criterion.criterion_id,
                        gap_type="conflict_gap",
                        severity="high",
                        description="Evidências favoráveis e restritivas coexistem para a mesma condição semântica.",
                        why_it_blocks_closure="O framework precisa de uma regra explícita de resolução de conflito antes de tratar o veredito como semanticamente fechado.",
                        policy_key=conflict_item.policy_key,
                        suggested_question="Quando evidências favoráveis e restritivas coexistem, como o framework deve resolver o conflito?",
                        suggested_options=conflict_item.allowed_options,
                        recommended_option=conflict_item.selected_option,
                        expected_after_state="A camada de grounding poderá resolver sinais contraditórios usando uma regra de política explícita.",
                        affected_stages=["semantic_ground", "epistemic_clarification_cycle", "answers", "qna"],
                    )
                )

        if evidences and any(item.status in {"missing", "weak_match"} and item.predicate == "privileged_access" for item in assessments):
            equivalence_item = self.domain_policy_service.get_item(policy_snapshot, "remote_admin_equivalence")
            if equivalence_item is not None:
                gaps.append(
                    SemanticGroundGap(
                        gap_id=f"gap:{criterion.criterion_id}:remote_admin_equivalence",
                        criterion_id=criterion.criterion_id,
                        gap_type="equivalence_gap",
                        severity="medium",
                        description="A evidência pode descrever acesso remoto ou operacional sem declarar acesso privilegiado explicitamente.",
                        why_it_blocks_closure="O framework precisa saber se atividade administrativa remota deve contar como acesso privilegiado neste caso.",
                        policy_key=equivalence_item.policy_key,
                        suggested_question="Neste caso, acesso administrativo remoto deve contar como acesso privilegiado para criticidade cibernética?",
                        suggested_options=equivalence_item.allowed_options,
                        recommended_option=equivalence_item.selected_option,
                        expected_after_state="A camada de grounding poderá tratar atividade administrativa remota como equivalente, parcialmente equivalente ou não equivalente a acesso privilegiado.",
                        affected_stages=["semantic_ground", "epistemic_clarification_cycle", "answers", "qna"],
                    )
                )

        if evidences and any(item.status == "weak_match" for item in assessments):
            indirect_item = self.domain_policy_service.get_item(policy_snapshot, "indirect_evidence_inference")
            if indirect_item is not None:
                gaps.append(
                    SemanticGroundGap(
                        gap_id=f"gap:{criterion.criterion_id}:indirect_evidence_inference",
                        criterion_id=criterion.criterion_id,
                        gap_type="evidence_gap",
                        severity="medium",
                        description="O framework encontrou apenas evidência fraca ou contextual para este critério.",
                        why_it_blocks_closure="A evidência atual é genérica demais para fechar o critério com segurança, salvo se o analista permitir inferência contextual explicitamente.",
                        policy_key=indirect_item.policy_key,
                        suggested_question="Neste caso, evidência fraca mas contextualmente alinhada deve contar para este critério?",
                        suggested_options=indirect_item.allowed_options,
                        recommended_option=indirect_item.selected_option,
                        needs_user_input=True,
                        expected_after_state="A camada de grounding poderá manter o critério aberto ou aceitar evidência contextual sob decisão explícita do analista.",
                        affected_stages=["semantic_ground", "epistemic_clarification_cycle", "answers", "qna"],
                    )
                )

        if any(item.status == "missing" for item in assessments) and not evidences:
            readable = _readable_criterion(question, criterion)
            gaps.append(
                SemanticGroundGap(
                    gap_id=f"gap:{criterion.criterion_id}:missing_evidence",
                    criterion_id=criterion.criterion_id,
                    gap_type="evidence_gap",
                    severity="medium",
                    description=f"Não foi encontrada evidência nas fontes para o critério “{readable}”.",
                    why_it_blocks_closure="O framework não conseguiu localizar, no conjunto de fontes atual, passagens que sustentem este critério.",
                    needs_user_input=True,
                    suggested_question=(
                        f"Não encontramos evidência para “{readable}”. "
                        "Como tratar essa ausência?"
                    ),
                    suggested_options=["treat_as_negative", "require_additional_sources", "keep_insufficient"],
                    recommended_option="keep_insufficient",
                    expected_after_state="A camada de grounding poderá diferenciar ausência de evidência, resposta negativa e necessidade de novas fontes.",
                    affected_stages=["semantic_ground", "knowledge_base"],
                )
            )

        if not assessments and conditions_by_id:
            readable = _readable_criterion(question, criterion)
            gaps.append(
                SemanticGroundGap(
                    gap_id=f"gap:{criterion.criterion_id}:formalization",
                    criterion_id=criterion.criterion_id,
                    gap_type="formalization_gap",
                    severity="medium",
                    description=f"O critério “{readable}” ainda não tem condições formais avaliáveis.",
                    why_it_blocks_closure="Sem condições explícitas, o framework não consegue provar satisfação ou falha de modo orientado por teoria.",
                    needs_user_input=True,
                    suggested_question=(
                        f"O critério “{readable}” não tem uma condição formal definida. "
                        "Como proceder?"
                    ),
                    suggested_options=["require_explicit_evidence", "infer_from_related_evidence", "keep_formalization_open"],
                    recommended_option="keep_formalization_open",
                    expected_after_state="A semantic bridge deverá emitir ou preservar uma condição formal explícita antes de rerodar o grounding.",
                    affected_stages=["semantic_bridge", "semantic_ground"],
                )
            )

        return gaps

    def build_prolog(
        self,
        links: list[SemanticGroundLink],
        condition_assessments: list[SemanticGroundConditionAssessment],
        gaps: list[SemanticGroundGap],
        policy_snapshot,
    ) -> str:
        def escape_prolog(value: object) -> str:
            return str(value).replace("\\", "\\\\").replace("'", "\\'")

        link_lines = [
            (
                f"semantic_ground_link('{escape_prolog(link.link_id)}', "
                f"'{escape_prolog(link.criterion_id)}', "
                f"'{escape_prolog(link.question_id)}', "
                f"'{escape_prolog(link.grounding_verdict)}')."
            )
            for link in links
        ]
        assessment_lines = [
            (
                f"grounded_condition('{escape_prolog(item.criterion_id)}', "
                f"'{escape_prolog(item.condition_id)}', "
                f"'{escape_prolog(item.predicate)}', "
                f"'{escape_prolog(item.status)}')."
            )
            for item in condition_assessments
        ]
        gap_lines = [
            (
                f"semantic_gap('{escape_prolog(item.gap_id)}', "
                f"'{escape_prolog(item.criterion_id)}', "
                f"'{escape_prolog(item.gap_type)}', "
                f"'{escape_prolog(item.severity)}')."
            )
            for item in gaps
        ]
        policy_lines = [
            (
                f"domain_policy('{escape_prolog(item.policy_key)}', "
                f"'{escape_prolog(item.selected_option)}')."
            )
            for item in policy_snapshot.items
        ]
        return "% Semantic ground generated by the v3 framework\n" + "\n".join(
            policy_lines + link_lines + assessment_lines + gap_lines
        ) + "\n"

    def _normalize_text(self, value: str) -> str:
        normalized_value = unicodedata.normalize("NFKD", value)
        ascii_like = "".join(character for character in normalized_value if not unicodedata.combining(character))
        return "".join(character.lower() if character.isalnum() else " " for character in ascii_like)


def get_job(job_id: str):
    from app.factories import get_generate_semantic_ground_service
    return get_generate_semantic_ground_service().get_job(job_id)
