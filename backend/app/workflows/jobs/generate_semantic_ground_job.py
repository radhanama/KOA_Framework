from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.domain_policy.service import DomainPolicyService
from app.features.generate_semantic_ground.schemas import (
    GenerateSemanticGroundJobResponse,
    GenerateSemanticGroundRequest,
    SemanticGroundAmbiguity,
    SemanticGroundConditionAssessment,
    SemanticGroundGap,
    SemanticGroundLink,
)
from app.features.user_information_needs.service import UserInformationNeedsService
from app.workflows.pipeline import PipelineBox, PipelineJob


class GenerateSemanticGroundJob(PipelineJob):
    def __init__(
        self,
        user_information_needs_service: UserInformationNeedsService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        super().__init__("generate_semantic_ground")
        self.user_information_needs_service = user_information_needs_service
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_ground")

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.session_id
            and box.get_ref("semantic_requirements_job_id")
            and box.get_ref("semantic_bridge_job_id")
            and box.get_ref("knowledge_base_id")
            and box.get_ref("ontology_bootstrap_job_id")
            and box.get_ref("ufo_projection_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        session = (
            self.user_information_needs_service.get_internal_session(box.session_id)
            if box.session_id
            else None
        )

        semantic_requirements_job = box.get_artifact("extract_semantic_requirements.response")
        if semantic_requirements_job is None:
            raise ValueError("extract_semantic_requirements.response not found in box.")

        semantic_bridge_job = box.get_artifact("generate_semantic_bridge.response")
        if semantic_bridge_job is None:
            raise ValueError("generate_semantic_bridge.response not found in box.")

        knowledge_base = box.get_artifact("generate_knowledge_base.response")
        if knowledge_base is None:
            raise ValueError("generate_knowledge_base.response not found in box.")

        semantic_requirements_payload = read_json(
            Path(semantic_requirements_job.semantic_requirements_path), default={}
        )
        question_frames_by_id = {
            question["question_id"]: question
            for question in semantic_requirements_payload.get("question_frames", [])
        }
        conditions_by_id = {
            condition["condition_id"]: condition
            for condition in semantic_requirements_payload.get("conditions", [])
        }
        ambiguities = [
            SemanticGroundAmbiguity.model_validate(
                {**ambiguity, "source_stage": "semantic_unpacking"}
            )
            for ambiguity in semantic_requirements_payload.get("ambiguities", [])
        ]
        policy_snapshot = self.domain_policy_service.build_snapshot(
            session.clarification_commitments if session is not None else []
        )
        bridge_conditions_by_criterion: dict[str, list] = {}
        for condition in semantic_bridge_job.conditions:
            bridge_conditions_by_criterion.setdefault(condition.criterion_id, []).append(condition)
        evidences_by_criterion: dict[str, list] = {}
        for evidence in knowledge_base.evidences:
            evidences_by_criterion.setdefault(evidence.criterion_id, []).append(evidence)

        condition_assessments: list[SemanticGroundConditionAssessment] = []
        links: list[SemanticGroundLink] = []
        gaps: list[SemanticGroundGap] = []

        for criterion in knowledge_base.criteria:
            question = question_frames_by_id.get(criterion.question_id, {})
            criterion_evidences = evidences_by_criterion.get(criterion.criterion_id, [])
            assessments_for_criterion: list[SemanticGroundConditionAssessment] = []
            for bridge_condition in bridge_conditions_by_criterion.get(criterion.criterion_id, []):
                assessment = self._assess_condition(
                    criterion_id=criterion.criterion_id,
                    bridge_condition=bridge_condition,
                    evidences=criterion_evidences,
                    policy_snapshot=policy_snapshot,
                )
                condition_assessments.append(assessment)
                assessments_for_criterion.append(assessment)

            satisfied = [item.condition_id for item in assessments_for_criterion if item.status == "satisfied"]
            missing = [item.condition_id for item in assessments_for_criterion if item.status == "missing"]
            contradictory = [
                item.condition_id for item in assessments_for_criterion if item.status == "conflicted"
            ]
            grounding_verdict = self._resolve_grounding_verdict(
                assessments_for_criterion, evidence_count=len(criterion_evidences)
            )
            criterion_gaps = self._build_gaps_for_criterion(
                criterion=criterion,
                question=question,
                conditions_by_id=conditions_by_id,
                assessments=assessments_for_criterion,
                evidences=criterion_evidences,
                policy_snapshot=policy_snapshot,
            )
            gaps.extend(criterion_gaps)
            concept_ids = question.get("target_concepts", criterion.target_concepts) or criterion.target_concepts
            links.append(
                SemanticGroundLink(
                    link_id=f"ground:{criterion.criterion_id}",
                    criterion_id=criterion.criterion_id,
                    question_id=criterion.question_id,
                    concept_ids=concept_ids[:6],
                    evidence_ids=[evidence.evidence_id for evidence in criterion_evidences[:5]],
                    support_type="formal_evaluable_grounding",
                    satisfied_condition_ids=satisfied,
                    missing_condition_ids=missing,
                    contradictory_condition_ids=contradictory,
                    grounding_verdict=grounding_verdict,
                    closure_status=self._resolve_closure_status(policy_snapshot, criterion_gaps),
                    gap_ids=[gap.gap_id for gap in criterion_gaps],
                    policy_item_keys=sorted({gap.policy_key for gap in criterion_gaps if gap.policy_key}),
                )
            )

        job_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        semantic_ground_path = job_dir / "semantic_ground.json"
        semantic_ground_prolog_path = job_dir / "semantic_ground.pl"
        semantic_ground_report_path = job_dir / "semantic_ground_report.json"
        notes = [
            "O semantic ground agora avalia condições semânticas explícitas e registra quais condições foram satisfeitas, faltantes ou conflitantes.",
            "Ambiguities from semantic unpacking are propagated here so the user can see which grounding gaps still need clarification.",
        ]

        ontology_bootstrap_job_id = str(box.get_ref("ontology_bootstrap_job_id", ""))
        ufo_projection_job_id = str(box.get_ref("ufo_projection_job_id", ""))
        knowledge_base_id = str(box.get_ref("knowledge_base_id", ""))
        semantic_bridge_job_id = str(box.get_ref("semantic_bridge_job_id", ""))
        semantic_requirements_job_id = str(box.get_ref("semantic_requirements_job_id", ""))

        semantic_ground_payload = {
            "links": [link.model_dump(mode="json") for link in links],
            "condition_assessments": [assessment.model_dump(mode="json") for assessment in condition_assessments],
            "gaps": [gap.model_dump(mode="json") for gap in gaps],
            "ambiguities": [ambiguity.model_dump(mode="json") for ambiguity in ambiguities],
            "policy_snapshot": policy_snapshot.model_dump(mode="json"),
            "bootstrap_job_id": ontology_bootstrap_job_id,
            "ufo_projection_job_id": ufo_projection_job_id,
            "notes": notes,
        }
        write_json(semantic_ground_path, semantic_ground_payload)
        prolog_content = self._build_prolog(links, condition_assessments, gaps, policy_snapshot)
        semantic_ground_prolog_path.write_text(prolog_content, encoding="utf-8")
        semantic_ground_report = {
            "session_id": box.session_id,
            "bootstrap_job_id": ontology_bootstrap_job_id,
            "ufo_projection_job_id": ufo_projection_job_id,
            "knowledge_base_id": knowledge_base_id,
            "semantic_bridge_job_id": semantic_bridge_job_id,
            "semantic_requirements_job_id": semantic_requirements_job_id,
            "link_count": len(links),
            "criteria_covered": sorted({link.criterion_id for link in links}),
            "grounding_verdict_counts": self._count_by_verdict(links),
            "ambiguity_count": len(ambiguities),
            "gap_count": len(gaps),
            "gap_type_counts": self._count_gaps_by_type(gaps),
            "policy_profile_id": policy_snapshot.profile_id,
            "policy_commitments_applied": policy_snapshot.commitments_applied,
            "closure_status": self._resolve_job_closure_status(links),
        }
        write_json(semantic_ground_report_path, semantic_ground_report)

        response = GenerateSemanticGroundJobResponse(
            job_id=job_id,
            status="completed",
            session_id=box.session_id,
            semantic_requirements_job_id=semantic_requirements_job_id,
            semantic_bridge_job_id=semantic_bridge_job_id,
            knowledge_base_id=knowledge_base_id,
            ontology_bootstrap_job_id=ontology_bootstrap_job_id,
            ufo_projection_job_id=ufo_projection_job_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            semantic_ground_path=str(semantic_ground_path),
            semantic_ground_prolog_path=str(semantic_ground_prolog_path),
            semantic_ground_report_path=str(semantic_ground_report_path),
            link_count=len(links),
            links=links,
            condition_assessments=condition_assessments,
            gaps=gaps,
            ambiguities=ambiguities,
            policy_snapshot=policy_snapshot,
            closure_status=self._resolve_job_closure_status(links),
            semantic_ground_report=semantic_ground_report,
            semantic_ground_prolog_content=prolog_content,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))

        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="semantic_ground_job_id",
        )
        box.set_artifact("generate_semantic_ground.response", response)
        box.set_artifact("generate_semantic_ground.job_id", response.job_id)
        box.set_artifact("generate_semantic_ground.links", response.links)
        box.set_artifact("generate_semantic_ground.artifact_directory", response.artifact_directory)

        run_dir = box.require_run_directory()
        write_json(
            run_dir / "generate_semantic_ground.result.json",
            response.model_dump(mode="json"),
        )
        return box

    def _assess_condition(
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
            "not authorized", "without access", "except", "forbidden", "prohibited",
            "vedada", "vedado", "nao autorizado", "nao permite", "sem acesso",
            "exceto", "proibido", "proibida",
        )
        remote_markers = (
            "remote", "vpn", "administrator", "admin", "administrative",
            "remoto", "administrador", "administrativo",
        )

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
                explanation = "The condition found conflicting signals, but the current domain policy prefers supportive evidence when conflict remains unresolved."
            elif conflict_policy == "prefer_restrictive_evidence":
                status = "missing"
                explanation = "The condition found conflicting signals, and the current domain policy prefers restrictive evidence until stronger support appears."
            else:
                status = "conflicted"
                explanation = "The condition found strong supporting evidence, but the same evidence context also contained restrictive markers, so the issue remains semantically conflicted."
        elif matched_evidence_ids and strongest_score >= 2.4:
            status = "satisfied"
            explanation = "The condition found sufficiently specific supporting evidence in the knowledge base and can be grounded."
            if equivalence_used:
                explanation = (
                    f"{explanation} A domain-policy equivalence was used via "
                    f"'{self._policy_option(policy_snapshot, 'remote_admin_equivalence')}'."
                )
        elif matched_evidence_ids:
            if indirect_policy == "allow_contextual_inference":
                status = "satisfied"
                explanation = "The condition found indirect but contextually relevant evidence, and the current domain policy allows contextual inference for this case."
            else:
                status = "weak_match"
                explanation = "The knowledge base found only weak or generic evidence for this condition, so the framework cannot safely ground it yet."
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

    def _resolve_grounding_verdict(
        self, assessments: list[SemanticGroundConditionAssessment], *, evidence_count: int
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

    def _resolve_closure_status(self, policy_snapshot, criterion_gaps: list[SemanticGroundGap]) -> str:
        if not criterion_gaps:
            return "closed_with_commitment" if policy_snapshot.commitments_applied > 0 else "closed"
        return "open_gap"

    def _resolve_job_closure_status(self, links: list[SemanticGroundLink]) -> str:
        if any(link.closure_status == "open_gap" for link in links):
            return "open_gap"
        if any(link.closure_status == "closed_with_commitment" for link in links):
            return "closed_with_commitment"
        return "closed"

    def _count_by_verdict(self, links: list[SemanticGroundLink]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for link in links:
            counts[link.grounding_verdict] = counts.get(link.grounding_verdict, 0) + 1
        return counts

    def _count_gaps_by_type(self, gaps: list[SemanticGroundGap]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for gap in gaps:
            counts[gap.gap_type] = counts.get(gap.gap_type, 0) + 1
        return counts

    def _policy_option(self, policy_snapshot, policy_key: str) -> str | None:
        item = self.domain_policy_service.get_item(policy_snapshot, policy_key)
        return item.selected_option if item else None

    def _build_gaps_for_criterion(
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
            gaps.append(
                SemanticGroundGap(
                    gap_id=f"gap:{criterion.criterion_id}:missing_evidence",
                    criterion_id=criterion.criterion_id,
                    gap_type="evidence_gap",
                    severity="medium",
                    description="A evidência contratual atual é insuficiente para satisfazer as condições semânticas requeridas.",
                    why_it_blocks_closure="O framework não consegue provar o critério porque as passagens contratuais relevantes não foram encontradas ou não existem no conjunto de fontes atual.",
                    needs_user_input=True,
                    suggested_question=f"Para o critério {criterion.criterion_id}, a ausência de evidência contratual deve ser tratada como resposta negativa ou como lacuna que exige novas fontes?",
                    suggested_options=["treat_as_negative", "require_additional_sources", "keep_insufficient"],
                    recommended_option="keep_insufficient",
                    expected_after_state="A camada de grounding poderá diferenciar ausência de evidência, resposta negativa e necessidade de novas fontes.",
                    affected_stages=["semantic_ground", "knowledge_base"],
                )
            )

        if not assessments and conditions_by_id:
            gaps.append(
                SemanticGroundGap(
                    gap_id=f"gap:{criterion.criterion_id}:formalization",
                    criterion_id=criterion.criterion_id,
                    gap_type="formalization_gap",
                    severity="medium",
                    description="O critério ainda não possui um conjunto de condições formais plenamente avaliável.",
                    why_it_blocks_closure="Sem condições explícitas, o framework não consegue provar satisfação ou falha de modo orientado por teoria.",
                    needs_user_input=True,
                    suggested_question=f"Para o critério {criterion.criterion_id}, qual condição formal deve ser exigida antes de rerodar o grounding?",
                    suggested_options=["requires_sensitive_information_evidence", "requires_privileged_access_evidence", "requires_critical_process_support", "requires_audit_right", "requires_subcontracting_rule", "keep_formalization_open"],
                    recommended_option="keep_formalization_open",
                    expected_after_state="A semantic bridge deverá emitir ou preservar uma condição formal explícita antes de rerodar o grounding.",
                    affected_stages=["semantic_bridge", "semantic_ground"],
                )
            )

        return gaps

    def _build_prolog(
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

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: GenerateSemanticGroundRequest) -> GenerateSemanticGroundJobResponse:
        from app.features.extract_semantic_requirements.schemas import SemanticRequirementsJobResponse
        from app.features.generate_knowledge_base.schemas import GenerateKnowledgeBaseJobResponse
        from app.features.generate_semantic_bridge.schemas import SemanticBridgeJobResponse

        sem_path = ARTIFACTS_DIR / "extract_semantic_requirements" / request.semantic_requirements_job_id / "job.json"
        bridge_path = ARTIFACTS_DIR / "generate_semantic_bridge" / request.semantic_bridge_job_id / "job.json"
        kb_path = ARTIFACTS_DIR / "generate_knowledge_base" / request.knowledge_base_id / "job.json"
        if not sem_path.exists():
            raise ValueError(f"Semantic requirements job '{request.semantic_requirements_job_id}' not found.")
        if not bridge_path.exists():
            raise ValueError(f"Semantic bridge job '{request.semantic_bridge_job_id}' not found.")
        if not kb_path.exists():
            raise ValueError(f"Knowledge base '{request.knowledge_base_id}' not found.")
        sem_resp = SemanticRequirementsJobResponse.model_validate(read_json(sem_path, {}))
        bridge_resp = SemanticBridgeJobResponse.model_validate(read_json(bridge_path, {}))
        kb_resp = GenerateKnowledgeBaseJobResponse.model_validate(read_json(kb_path, {}))
        box = PipelineBox()
        box.session_id = request.session_id
        box.set_artifact("extract_semantic_requirements.response", sem_resp)
        box.set_artifact("generate_semantic_bridge.response", bridge_resp)
        box.set_artifact("generate_knowledge_base.response", kb_resp)
        box.set_ref("semantic_requirements_job_id", request.semantic_requirements_job_id)
        box.set_ref("semantic_bridge_job_id", request.semantic_bridge_job_id)
        box.set_ref("knowledge_base_id", request.knowledge_base_id)
        box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
        box.set_ref("ufo_projection_job_id", request.ufo_projection_job_id)
        self.execute(box)
        response = box.get_artifact("generate_semantic_ground.response")
        if not isinstance(response, GenerateSemanticGroundJobResponse):
            raise ValueError("Job did not produce a GenerateSemanticGroundJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateSemanticGroundJobResponse | None:
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateSemanticGroundJobResponse.model_validate(read_json(path, {}))
