from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.domain_policy.service import DomainPolicyService
from app.extract_semantic_requirements.service import ExtractSemanticRequirementsService
from app.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.generate_semantic_bridge.service import GenerateSemanticBridgeService
from app.generate_semantic_ground.schemas import (
    GenerateSemanticGroundJobResponse,
    GenerateSemanticGroundRequest,
    SemanticGroundAmbiguity,
    SemanticGroundConditionAssessment,
    SemanticGroundGap,
    SemanticGroundLink,
)
from app.generate_ufo_projection.service import GenerateUfoProjectionService
from app.knowledge_base.service import KnowledgeBaseService
from app.user_information_needs.service import UserInformationNeedsService


class GenerateSemanticGroundService:
    def __init__(
        self,
        extract_semantic_requirements_service: ExtractSemanticRequirementsService,
        generate_semantic_bridge_service: GenerateSemanticBridgeService,
        knowledge_base_service: KnowledgeBaseService,
        generate_ontology_bootstrap_service: GenerateOntologyBootstrapService,
        generate_ufo_projection_service: GenerateUfoProjectionService,
        user_information_needs_service: UserInformationNeedsService,
        domain_policy_service: DomainPolicyService,
    ) -> None:
        self.extract_semantic_requirements_service = extract_semantic_requirements_service
        self.generate_semantic_bridge_service = generate_semantic_bridge_service
        self.knowledge_base_service = knowledge_base_service
        self.generate_ontology_bootstrap_service = generate_ontology_bootstrap_service
        self.generate_ufo_projection_service = generate_ufo_projection_service
        self.user_information_needs_service = user_information_needs_service
        self.domain_policy_service = domain_policy_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_semantic_ground")

    def start_job(
        self, payload: GenerateSemanticGroundRequest
    ) -> GenerateSemanticGroundJobResponse:
        session = (
            self.user_information_needs_service.get_internal_session(payload.session_id)
            if payload.session_id
            else None
        )
        semantic_requirements_job = self.extract_semantic_requirements_service.get_job(
            payload.semantic_requirements_job_id
        )
        if semantic_requirements_job is None:
            raise ValueError(
                f"Semantic requirements job '{payload.semantic_requirements_job_id}' was not found."
            )
        semantic_bridge_job = self.generate_semantic_bridge_service.get_job(
            payload.semantic_bridge_job_id
        )
        if semantic_bridge_job is None:
            raise ValueError(
                f"Semantic bridge job '{payload.semantic_bridge_job_id}' was not found."
            )
        knowledge_base = self.knowledge_base_service.get_knowledge_base(payload.knowledge_base_id)
        if knowledge_base is None:
            raise ValueError(f"Knowledge base '{payload.knowledge_base_id}' was not found.")
        bootstrap_job = self.generate_ontology_bootstrap_service.get_job(payload.ontology_bootstrap_job_id)
        if bootstrap_job is None:
            raise ValueError(
                f"Ontology bootstrap job '{payload.ontology_bootstrap_job_id}' was not found."
            )
        ufo_job = self.generate_ufo_projection_service.get_job(payload.ufo_projection_job_id)
        if ufo_job is None:
            raise ValueError(f"UFO projection job '{payload.ufo_projection_job_id}' was not found.")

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
                item.condition_id for item in assessments_for_criterion if item.status == "contradicted"
            ]
            grounding_verdict = self._resolve_grounding_verdict(
                assessments_for_criterion,
                evidence_count=len(criterion_evidences),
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
            "Semantic ground now evaluates explicit semantic conditions and records which conditions were satisfied, missing, or contradictory.",
            "Ambiguities from semantic unpacking are propagated here so the user can see which grounding gaps still need clarification.",
        ]
        semantic_ground_payload = {
            "links": [link.model_dump(mode="json") for link in links],
            "condition_assessments": [
                assessment.model_dump(mode="json") for assessment in condition_assessments
            ],
            "gaps": [gap.model_dump(mode="json") for gap in gaps],
            "ambiguities": [ambiguity.model_dump(mode="json") for ambiguity in ambiguities],
            "policy_snapshot": policy_snapshot.model_dump(mode="json"),
            "bootstrap_job_id": payload.ontology_bootstrap_job_id,
            "ufo_projection_job_id": payload.ufo_projection_job_id,
            "notes": notes,
        }
        write_json(semantic_ground_path, semantic_ground_payload)
        prolog_content = self._build_prolog(links, condition_assessments, gaps, policy_snapshot)
        semantic_ground_prolog_path.write_text(prolog_content, encoding="utf-8")
        semantic_ground_report = {
            "session_id": payload.session_id,
            "bootstrap_job_id": payload.ontology_bootstrap_job_id,
            "ufo_projection_job_id": payload.ufo_projection_job_id,
            "knowledge_base_id": payload.knowledge_base_id,
            "semantic_bridge_job_id": payload.semantic_bridge_job_id,
            "semantic_requirements_job_id": payload.semantic_requirements_job_id,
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
            session_id=payload.session_id,
            semantic_requirements_job_id=payload.semantic_requirements_job_id,
            semantic_bridge_job_id=payload.semantic_bridge_job_id,
            knowledge_base_id=payload.knowledge_base_id,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            ufo_projection_job_id=payload.ufo_projection_job_id,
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
        return response

    def get_job(self, job_id: str) -> GenerateSemanticGroundJobResponse | None:
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateSemanticGroundJobResponse.model_validate(payload)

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
        lower_terms = [term.lower() for term in bridge_condition.evidence_terms]
        negative_markers = ("not", "without", "except", "forbidden", "prohibited", "vedada", "vedado")
        remote_markers = ("remote", "vpn", "administrator", "admin", "administrative")

        contradiction_found = False
        equivalence_used = False
        for evidence in evidences:
            haystack = f"{evidence.clause_title} {evidence.evidence_excerpt} {' '.join(evidence.matched_terms)}".lower()
            local_matches = [term for term in lower_terms if term and term in haystack]
            if (
                not local_matches
                and bridge_condition.predicate == "privileged_access"
                and self._policy_option(policy_snapshot, "remote_admin_equivalence") != "not_equivalent"
                and any(marker in haystack for marker in remote_markers)
            ):
                local_matches = ["remote_admin_equivalence"]
                equivalence_used = True
            if not local_matches:
                continue
            matched_evidence_ids.append(evidence.evidence_id)
            matched_terms.extend(local_matches)
            if any(marker in haystack for marker in negative_markers) and bridge_condition.expected_value == "present":
                contradiction_found = True

        if contradiction_found:
            status = "contradicted"
            explanation = (
                "The condition matched lexical evidence, but the surrounding evidence also contained negative or restrictive markers."
            )
        elif matched_evidence_ids:
            status = "satisfied"
            explanation = (
                "The condition found supporting evidence in the knowledge base and can be grounded."
            )
            if equivalence_used:
                explanation = (
                    f"{explanation} A domain-policy equivalence was used via "
                    f"'{self._policy_option(policy_snapshot, 'remote_admin_equivalence')}'."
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
            assessment_basis="policy_equivalence" if equivalence_used else "heuristic_match",
            matched_evidence_ids=matched_evidence_ids[:5],
            matched_terms=sorted(set(matched_terms))[:10],
            explanation=explanation,
            policy_item_key="remote_admin_equivalence" if equivalence_used else None,
        )

    def _resolve_grounding_verdict(
        self,
        assessments: list[SemanticGroundConditionAssessment],
        *,
        evidence_count: int,
    ) -> str:
        if any(item.status == "contradicted" for item in assessments):
            return "contradictory"
        if assessments and all(item.status == "satisfied" for item in assessments):
            return "grounded"
        if any(item.status == "satisfied" for item in assessments):
            return "partially_grounded"
        if evidence_count > 0:
            return "underspecified"
        return "ungrounded"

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
                        description="The final classification depends on how the framework defines high cybersecurity criticality.",
                        why_it_blocks_closure="Without an explicit threshold policy, the framework cannot close the final classification with full semantic confidence.",
                        policy_key=threshold_item.policy_key,
                        suggested_question="For this case, what should count as high cybersecurity criticality?",
                        suggested_options=threshold_item.allowed_options,
                        recommended_option=threshold_item.selected_option,
                        expected_after_state="The grounding layer can classify contracts under an explicit high-criticality threshold.",
                        affected_stages=["semantic_ground", "epistemic_clarification_cycle", "answers", "qna"],
                    )
                )

        if any(item.status == "contradicted" for item in assessments):
            conflict_item = self.domain_policy_service.get_item(policy_snapshot, "conflict_resolution_priority")
            if conflict_item is not None:
                gaps.append(
                    SemanticGroundGap(
                        gap_id=f"gap:{criterion.criterion_id}:conflict_resolution",
                        criterion_id=criterion.criterion_id,
                        gap_type="conflict_gap",
                        severity="high",
                        description="Supportive and restrictive evidence coexist for the same semantic condition.",
                        why_it_blocks_closure="The framework needs an explicit conflict-resolution rule before treating the verdict as semantically closed.",
                        policy_key=conflict_item.policy_key,
                        suggested_question="When supportive and restrictive evidence coexist, how should the framework resolve the conflict?",
                        suggested_options=conflict_item.allowed_options,
                        recommended_option=conflict_item.selected_option,
                        expected_after_state="The grounding layer can resolve contradictory signals using an explicit policy rule.",
                        affected_stages=["semantic_ground", "epistemic_clarification_cycle", "answers", "qna"],
                    )
                )

        if evidences and any(item.status == "missing" and item.predicate == "privileged_access" for item in assessments):
            equivalence_item = self.domain_policy_service.get_item(policy_snapshot, "remote_admin_equivalence")
            if equivalence_item is not None:
                gaps.append(
                    SemanticGroundGap(
                        gap_id=f"gap:{criterion.criterion_id}:remote_admin_equivalence",
                        criterion_id=criterion.criterion_id,
                        gap_type="equivalence_gap",
                        severity="medium",
                        description="The evidence may describe remote or operational access without stating privileged access explicitly.",
                        why_it_blocks_closure="The framework needs to know whether remote administrative activity should count as privileged access in this case.",
                        policy_key=equivalence_item.policy_key,
                        suggested_question="Should remote administrative access count as privileged access for cybersecurity criticality in this case?",
                        suggested_options=equivalence_item.allowed_options,
                        recommended_option=equivalence_item.selected_option,
                        expected_after_state="The grounding layer can treat remote administrative activity as equivalent, partial, or non-equivalent to privileged access.",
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
                    description="The current contract evidence is insufficient to satisfy the required semantic conditions.",
                    why_it_blocks_closure="The framework cannot prove the criterion because the relevant contract passages have not been found or do not exist in the current source set.",
                    needs_user_input=False,
                    expected_after_state="Additional evidence or additional source types would be needed to close this criterion formally.",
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
                    description="The criterion does not yet have a fully evaluable formal condition set.",
                    why_it_blocks_closure="Without explicit conditions, the framework cannot prove satisfaction or failure in a theory-driven way.",
                    needs_user_input=False,
                    expected_after_state="The semantic bridge should emit explicit conditions for this criterion before grounding is rerun.",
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
        return "% Semantic ground generated by the v1 framework\n" + "\n".join(
            policy_lines + link_lines + assessment_lines + gap_lines
        ) + "\n"
