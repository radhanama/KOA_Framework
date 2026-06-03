from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.answer_enhancer.service import AnswerEnhancerService
from koa.features.execute_onboarding.schemas import (
    OnboardingAlignmentIssue,
    OnboardingAmbiguityIssue,
    OnboardingContractDetailResponse,
    OnboardedContractArtifact,
    OnboardingDisambiguationEvent,
    OnboardingJobResponse,
)
from koa.features.execute_onboarding.semantic_transformation.schemas import ClauseArtifact, ContractModelArtifact
from koa.features.execute_onboarding.semantic_transformation.service import SemanticTransformationService
from koa.features.execute_onboarding.source_linking.service import SourceLinkingService
from koa.features.execute_onboarding.trust_support.service import TrustSupportService
from koa.features.multiple_data_sources.service import MultipleDataSourcesService
from koa.features.user_information_needs.service import UserInformationNeedsService
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class ExecuteOnboardingJob(PipelineJob):
    def __init__(
        self,
        *,
        job_name: str = "execute_onboarding",
        artifact_prefix: str = "execute_onboarding",
        governed_mode: bool | None = None,
    ) -> None:
        super().__init__(job_name)
        self.artifact_prefix = artifact_prefix
        self.governed_mode = governed_mode
        self.semantic_transformation = SemanticTransformationService()
        self.source_linking = SourceLinkingService()
        self.trust_support = TrustSupportService()
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "execute_onboarding")

    def metadata(self) -> JobMetadata:
        if self.governed_mode:
            return JobMetadata(
                slug=self.job_name,
                label="Governed onboarding",
                summary="Re-reading with ontology bootstrap, alignment, and LLM disambiguation.",
                description=(
                    "Second onboarding pass: re-reads each document using the gold "
                    "record's frozen vocabulary (ontology bootstrap) as a template, "
                    "aligning extracted facts to the case ontology with LLM "
                    "disambiguation. Produces the ontology-aligned artifacts used "
                    "downstream."
                ),
                inputs=["Source documents", "Ontology bootstrap (gold vocabulary)"],
                outputs=["Ontology-aligned onboarding artifacts (per document)"],
                role="formal",
            )
        return JobMetadata(
            slug=self.job_name,
            label="Structural onboarding",
            summary="Document reading, clause extraction, and base artifacts.",
            description=(
                "First onboarding pass: reads each source document with the LLM and "
                "extracts structured facts (no ontology anchor yet). These raw "
                "artifacts feed gold-record election in the bootstrap step."
            ),
            inputs=["Source documents (records → .txt)", "LLM"],
            outputs=["Raw onboarding artifacts (per document)"],
            role="primary",
        )

    @property
    def source_service(self) -> MultipleDataSourcesService:
        from koa.factories import get_multiple_data_sources_service
        return get_multiple_data_sources_service()

    @property
    def user_information_needs_service(self) -> UserInformationNeedsService:
        from koa.factories import get_user_information_needs_service
        return get_user_information_needs_service()

    @property
    def answer_enhancer_service(self) -> AnswerEnhancerService:
        from koa.factories import get_answer_enhancer_service
        return get_answer_enhancer_service()

    def validate(self, box: PipelineBox) -> bool:
        if not box.source_id:
            return False
        if box.file_paths:
            return True
        source = self.source_service.registry.get(box.source_id)
        return bool(source and source.selected_file_paths)

    def execute(self, box: PipelineBox) -> PipelineBox:
        source = self.source_service.registry.get(box.source_id or "")
        if source is None:
            raise ValueError(f"Source '{box.source_id}' was not found.")

        file_paths = list(box.file_paths) or source.selected_file_paths
        if not file_paths:
            raise ValueError("No files were selected for onboarding.")

        session_id = box.session_id
        internal_session = (
            self.user_information_needs_service.get_internal_session(session_id)
            if session_id
            else None
        )

        effective_governed_mode = (
            self.governed_mode
            if self.governed_mode is not None
            else box.onboarding_options.governed_mode
        )

        # In non-governed (bootstrap) mode, use the stratified sample produced by
        # PrepareKoaSourceJob when available — avoids running the expensive
        # initial onboarding on the full corpus.
        if not effective_governed_mode:
            bootstrap_paths = box.artifacts.get("bootstrap_file_paths")
            if bootstrap_paths:
                file_paths = [p for p in file_paths if p in set(bootstrap_paths)]
                if not file_paths:
                    file_paths = list(bootstrap_paths)  # fallback: use sample directly
        use_llm_disambiguation = box.onboarding_options.use_llm_disambiguation
        disambiguation_mode = box.onboarding_options.disambiguation_mode

        # Optional instance hook: a callable registered on the Box by the active
        # instance that returns extra Prolog lines (e.g. typed role relations)
        # to append to each contract's ontology context. The framework stays
        # domain-agnostic — it neither knows nor cares what the lines mean.
        role_extractor = box.artifacts.get("contract_role_extractor")

        job_id = str(uuid4())
        job_dir = ensure_directory(self.jobs_dir / job_id)
        contract_dir = ensure_directory(job_dir / "contracts")
        contract_prolog_dir = ensure_directory(job_dir / "contracts_prolog")
        source_links_dir = ensure_directory(job_dir / "source_links")
        trust_dir = ensure_directory(job_dir / "trust_reports")
        ambiguity_report_path = job_dir / "ambiguity_report.json"
        disambiguation_log_path = job_dir / "disambiguation_log.json"
        alignment_report_path = job_dir / "bootstrap_alignment_report.json"

        created_at = datetime.now(timezone.utc)
        contracts: list[OnboardedContractArtifact] = []
        ambiguity_report: list[OnboardingAmbiguityIssue] = []
        disambiguation_log: list[OnboardingDisambiguationEvent] = []
        bootstrap_payload = self._get_bootstrap_payload(box)
        allowed_metadata_keys = set(bootstrap_payload.get("allowed_metadata_keys", []))
        allowed_fact_types = set(bootstrap_payload.get("allowed_fact_types", []))
        selected_gold_contract_ids = set(
            bootstrap_payload.get("selected_gold_contract_ids", [])
            or bootstrap_payload.get("summary", {}).get("selected_gold_contract_ids", [])
        )
        alignment_issues: list[OnboardingAlignmentIssue] = []

        for file_path in file_paths:
            path = Path(file_path)
            source_text = self.semantic_transformation.read_text(path)
            contract = self.semantic_transformation.transform_from_text(path, source_text)
            deterministic_contract = contract
            llm_clause_facts: list[dict[str, str]] = []

            if (
                internal_session is not None
                and internal_session.has_api_key
                and use_llm_disambiguation
            ):
                contract = self._apply_clause_guardrail(
                    contract=contract,
                    source_text=source_text,
                    provider=internal_session.provider,
                    api_key=internal_session.api_key,
                    preferred_model=internal_session.llm_model,
                )
                segmentation_review = self._build_segmentation_disambiguation(
                    contract=contract,
                    deterministic_contract=deterministic_contract,
                )
                if segmentation_review is not None:
                    ambiguity_report.append(segmentation_review["issue"])
                    disambiguation_log.append(segmentation_review["event"])
                llm_clause_facts = self._generate_llm_clause_facts(
                    contract=contract,
                    provider=internal_session.provider,
                    api_key=internal_session.api_key,
                    preferred_model=internal_session.llm_model,
                )

            rule_based_clause_facts = self._generate_rule_based_clause_facts(contract)
            clause_facts = self._merge_clause_facts(rule_based_clause_facts, llm_clause_facts)

            # Instance-provided ontology enrichment (extra Prolog lines). Only on
            # the governed pass (final artifacts) to avoid re-extracting on the
            # bootstrap sample. The extractor itself decides whether it has what
            # it needs (provider/api key) and returns [] otherwise.
            extra_ontology_lines: list[str] = []
            if role_extractor is not None and effective_governed_mode and internal_session is not None:
                try:
                    extra_ontology_lines = list(
                        role_extractor(contract=contract, session=internal_session) or []
                    )
                except Exception:
                    extra_ontology_lines = []

            if (
                use_llm_disambiguation
                and internal_session is not None
                and internal_session.has_api_key
                and self._is_ambiguous_contract(contract)
            ):
                decision = self._build_disambiguation_note(contract, internal_session)
                if decision:
                    contract.metadata["ambiguity_detected"] = 1
                    contract.metadata["llm_disambiguation_note"] = decision["rationale"]
                    ambiguity_report.append(
                        OnboardingAmbiguityIssue(
                            contract_id=contract.contract_id,
                            issue_type="structure_ambiguity",
                            question=decision["question"],
                            resolution_mode=disambiguation_mode,
                            context_excerpt=contract.raw_text_preview[:220],
                        )
                    )
                    disambiguation_log.append(
                        OnboardingDisambiguationEvent(
                            contract_id=contract.contract_id,
                            resolved_by="llm",
                            question=decision["question"],
                            selected_option=decision["selected_option"],
                            rejected_option=decision.get("rejected_option"),
                            comparison_summary=decision.get("comparison_summary"),
                            rationale=decision["rationale"],
                            likely_sections=decision["likely_sections"],
                        )
                    )
            elif self._is_ambiguous_contract(contract):
                ambiguity_report.append(
                    OnboardingAmbiguityIssue(
                        contract_id=contract.contract_id,
                        issue_type="structure_ambiguity",
                        question="How should the document be read and segmented into clauses or sections?",
                        resolution_mode=disambiguation_mode,
                        context_excerpt=contract.raw_text_preview[:220],
                    )
                )

            if effective_governed_mode and bootstrap_payload:
                alignment_issues.extend(
                    self._build_alignment_issues(
                        contract=contract,
                        allowed_metadata_keys=allowed_metadata_keys,
                        allowed_fact_types=allowed_fact_types,
                        selected_gold_contract_ids=selected_gold_contract_ids,
                        generated_clause_facts=clause_facts,
                    )
                )

            links = self.source_linking.build_links(contract)
            trust = self.trust_support.build_report(contract, links)

            contract_path = contract_dir / f"{contract.contract_id}.json"
            contract_prolog_path = contract_prolog_dir / f"{contract.contract_id}.pl"
            links_path = source_links_dir / f"{contract.contract_id}.json"
            trust_path = trust_dir / f"{contract.contract_id}.json"

            write_json(contract_path, contract.model_dump(mode="json"))
            contract_prolog_path.write_text(
                self._build_contract_prolog(contract, clause_facts, extra_ontology_lines),
                encoding="utf-8",
            )
            write_json(links_path, links.model_dump(mode="json"))
            write_json(trust_path, trust.model_dump(mode="json"))

            contracts.append(
                OnboardedContractArtifact(
                    contract_id=contract.contract_id,
                    source_path=str(path),
                    file_type=path.suffix.lower().lstrip("."),
                    text_length=contract.text_length,
                    clause_count=len(contract.clauses),
                    contract_model_path=str(contract_path),
                    contract_prolog_path=str(contract_prolog_path),
                    source_links_path=str(links_path),
                    trust_report_path=str(trust_path),
                )
            )

        response = OnboardingJobResponse(
            job_id=job_id,
            status="completed",
            source_id=source.source_id,
            source_name=source.name,
            file_count=len(file_paths),
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            contracts=contracts,
            message="Onboarding completed successfully.",
            governed_mode=effective_governed_mode,
            ontology_bootstrap_job_id=str(
                box.upstream_jobs.get("generate_ontology_bootstrap")
                or box.get_ref("ontology_bootstrap_job_id")
                or ""
            ) or None,
            alignment_report_path=str(alignment_report_path) if effective_governed_mode else None,
            ambiguity_report_path=str(ambiguity_report_path) if ambiguity_report else None,
            disambiguation_log_path=str(disambiguation_log_path) if disambiguation_log else None,
            alignment_issues=alignment_issues,
            ambiguity_issues=ambiguity_report,
            disambiguation_events=disambiguation_log,
        )
        if effective_governed_mode:
            write_json(
                alignment_report_path,
                {
                    "ontology_bootstrap_job_id": response.ontology_bootstrap_job_id,
                    "issues": [issue.model_dump(mode="json") for issue in alignment_issues],
                },
            )
        if ambiguity_report:
            write_json(
                ambiguity_report_path,
                {"issues": [issue.model_dump(mode="json") for issue in ambiguity_report]},
            )
        if disambiguation_log:
            write_json(
                disambiguation_log_path,
                {"events": [event.model_dump(mode="json") for event in disambiguation_log]},
            )
        ref_name = f"{self.artifact_prefix}_job_id"
        if self.artifact_prefix == "execute_onboarding":
            ref_name = "onboarding_job_id"
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name=ref_name,
        )
        if self.artifact_prefix == "execute_onboarding":
            box.set_ref("structural_onboarding_job_id", response.job_id)
            box.metadata["onboarding_artifact_directory"] = response.artifact_directory
        if self.artifact_prefix == "execute_onboarding_governed":
            box.set_ref("governed_onboarding_job_id", response.job_id)
            box.set_ref("onboarding_job_id", response.job_id)
        # Persist a flat job.json so GET endpoints can rebuild the response
        # without depending on the artifact_store backing.
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        box.set_artifact(f"{self.artifact_prefix}.response", response)
        box.set_artifact(f"{self.artifact_prefix}.job_id", response.job_id)
        box.set_artifact(f"{self.artifact_prefix}.contracts", response.contracts)
        box.set_artifact(f"{self.artifact_prefix}.artifact_directory", response.artifact_directory)
        return box

    def _get_bootstrap_payload(self, box: PipelineBox) -> dict:
        bootstrap_resp = box.get_artifact("generate_ontology_bootstrap.response")
        if bootstrap_resp is None:
            return {}
        return getattr(bootstrap_resp, "ontology_bootstrap_payload", None) or {}

    def _is_ambiguous_contract(self, contract: ContractModelArtifact) -> bool:
        return len(contract.clauses) <= 1 or contract.clauses[0].clause_id == "document_body"

    def _build_disambiguation_note(self, contract, internal_session) -> dict | None:
        prompt = json.dumps(
            {
                "instruction": (
                    "The onboarding parser found an ambiguous structure. "
                    "Answer in strict JSON with the keys selected_option, rejected_option, comparison_summary, rationale and likely_sections. "
                    "Explain in English which structural interpretation seems safer. "
                    "Do not invent clauses. Base yourself only on the raw preview."
                ),
                "contract_id": contract.contract_id,
                "source_name": contract.source_name,
                "raw_text_preview": contract.raw_text_preview,
            },
            ensure_ascii=True,
        )
        try:
            payload, _model = self.answer_enhancer_service.generate_json(
                provider=internal_session.provider,
                api_key=internal_session.api_key,
                preferred_model=internal_session.llm_model,
                prompt=prompt,
            )
            parsed = json.loads(payload)
            rationale = str(parsed.get("rationale", "")).strip()
            if not rationale:
                return None
            question = (
                "Does this file look like a single contract body usable for onboarding, or only a listing/page without enough contractual body?"
            )
            return {
                "question": question,
                "selected_option": str(parsed.get("selected_option", "")).strip() or None,
                "rejected_option": str(parsed.get("rejected_option", "")).strip() or None,
                "comparison_summary": str(parsed.get("comparison_summary", "")).strip() or None,
                "rationale": rationale,
                "likely_sections": [
                    str(item).strip()
                    for item in parsed.get("likely_sections", [])
                    if str(item).strip()
                ][:5],
            }
        except Exception:
            return None

    def _build_alignment_issues(
        self,
        contract: ContractModelArtifact,
        allowed_metadata_keys: set[str],
        allowed_fact_types: set[str],
        selected_gold_contract_ids: set[str],
        generated_clause_facts: list[dict[str, str]],
    ) -> list[OnboardingAlignmentIssue]:
        issues: list[OnboardingAlignmentIssue] = []
        effective_allowed_metadata_keys = set(allowed_metadata_keys)
        effective_allowed_fact_types = set(allowed_fact_types)

        is_selected_gold_contract = contract.contract_id in selected_gold_contract_ids
        if is_selected_gold_contract:
            effective_allowed_metadata_keys.update(str(key) for key in contract.metadata.keys())
            effective_allowed_fact_types.update(
                self._slugify_fact_type(clause.title)
                for clause in contract.clauses
                if self._slugify_fact_type(clause.title)
            )
            effective_allowed_fact_types.update(
                self._slugify_fact_type(item.get("fact_type", ""))
                for item in generated_clause_facts
                if self._slugify_fact_type(item.get("fact_type", ""))
            )

        for key in contract.metadata.keys():
            if effective_allowed_metadata_keys and key not in effective_allowed_metadata_keys:
                issues.append(
                    OnboardingAlignmentIssue(
                        contract_id=contract.contract_id,
                        issue_type="metadata_key_outside_bootstrap",
                        field=key,
                        severity="warning",
                        title=f"Metadata '{key}' is not yet covered by the bootstrap",
                        message="This key appeared in this contract, but it is not yet part of the case's frozen vocabulary.",
                        why_it_happened="The bootstrap was frozen from the gold contracts, and this key did not appear in the same form in that initial synthesis.",
                        action_taken="The metadata remains recorded in the governed contract and can be incorporated in a future bootstrap expansion.",
                        bootstrap_status="expansion_candidate",
                    )
                )
        for clause in contract.clauses:
            fact_type = self._slugify_fact_type(clause.title)
            if effective_allowed_fact_types and fact_type not in effective_allowed_fact_types:
                issues.append(
                    OnboardingAlignmentIssue(
                        contract_id=contract.contract_id,
                        issue_type="clause_theme_outside_bootstrap",
                        field=fact_type,
                        severity="info",
                        clause_id=clause.clause_id,
                        title=clause.title,
                        message="The clause was preserved, but the theme derived from its heading is not yet frozen in the bootstrap.",
                        why_it_happened=(
                            "The bootstrap was built from the gold contracts, and the governed segmentation of this clause produced a theme that did not appear in the same way in the frozen vocabulary."
                        ),
                        action_taken=(
                            "The clause remains in the governed Prolog; it was only marked as a candidate to expand the bootstrap, not discarded."
                        ),
                        bootstrap_status="expansion_candidate",
                    )
                )
        for item in generated_clause_facts:
            fact_type = self._slugify_fact_type(item.get("fact_type", ""))
            if not fact_type:
                continue
            if effective_allowed_fact_types and fact_type not in effective_allowed_fact_types:
                issues.append(
                    OnboardingAlignmentIssue(
                        contract_id=contract.contract_id,
                        issue_type="clause_fact_outside_bootstrap",
                        field=fact_type,
                        severity="info",
                        clause_id=item.get("clause_id"),
                        title=item.get("value", "")[:140] or fact_type,
                        message="A fact extracted from this clause is not yet part of the bootstrap's frozen vocabulary.",
                        why_it_happened=(
                            "The fact was preserved in the contract Prolog, but its semantic type had not yet been frozen across the gold contracts."
                        ),
                        action_taken="The fact remains recorded in the governed Prolog and was marked as a candidate to expand the bootstrap.",
                        bootstrap_status="expansion_candidate",
                    )
                )
        return issues

    def _build_segmentation_disambiguation(
        self,
        *,
        contract: ContractModelArtifact,
        deterministic_contract: ContractModelArtifact,
    ) -> dict[str, object] | None:
        status = str(contract.metadata.get("clause_guardrail_status", "")).strip()
        if not status:
            return None

        selected_strategy = str(
            contract.metadata.get("clause_guardrail_selected_strategy", "deterministic")
        ).strip() or "deterministic"
        document_assessment = str(contract.metadata.get("document_assessment", "")).strip()
        deterministic_count = int(
            contract.metadata.get("clause_guardrail_deterministic_count", len(deterministic_contract.clauses))
        )
        llm_count = int(contract.metadata.get("clause_guardrail_header_count", 0) or 0)
        confidence = int(contract.metadata.get("clause_guardrail_confidence", 0) or 0)
        model_name = str(contract.metadata.get("clause_guardrail_model", "")).strip()

        if document_assessment == "non_contract_body":
            question = "Does the uploaded file contain a useful contract body for onboarding, or only auxiliary material/listing content without usable clauses?"
            rationale = (
                f"The LLM review concluded that the file does not provide enough contractual body for initial segmentation. "
                f"Deterministic count: {deterministic_count}. LLM count: {llm_count}. Estimated confidence: {confidence}%."
            )
            selected_option = "Treat the file as non-contractual at this stage"
            rejected_option = "Force an initial contractual segmentation"
            comparison_summary = "The option to force initial clauses was rejected because the text behaves more like auxiliary material, a listing, or a block without useful contractual body."
            decision_factors = [
                f"The deterministic reading found {deterministic_count} block(s).",
                f"The LLM reading found {llm_count} valid header(s).",
                f"Estimated review confidence: {confidence}%.",
            ]
        elif selected_strategy == "llm":
            question = "Should segmentation follow every detected header occurrence literally, or prioritize only the main clauses from the contract body?"
            rationale = (
                f"The LLM reading was selected because it concentrated the segmentation on the main contract clauses and discarded annexes or auxiliary blocks. "
                f"Deterministic count: {deterministic_count}. LLM count: {llm_count}. Estimated confidence: {confidence}%."
            )
            selected_option = "Use the LLM reading as the primary segmentation for initial onboarding"
            rejected_option = "Keep the initial deterministic reading"
            comparison_summary = "The deterministic reading was rejected because it retained more structural noise, while the LLM review preserved the main contract body with fewer annexes and auxiliary blocks."
            decision_factors = [
                f"The deterministic reading found {deterministic_count} block(s).",
                f"The LLM reading found {llm_count} main clause(s)/section(s).",
                f"Estimated review confidence: {confidence}%.",
            ]
        else:
            question = "Did the LLM reading provide a better enough segmentation to replace the initial deterministic reading?"
            rationale = (
                f"The deterministic reading was kept because the LLM proposal did not achieve enough anchoring in the main contract text. "
                f"Deterministic count: {deterministic_count}. LLM count: {llm_count}. Estimated confidence: {confidence}%."
            )
            selected_option = "Keep the initial deterministic reading"
            rejected_option = "Use the LLM reading as the primary segmentation for initial onboarding"
            comparison_summary = "The LLM-based alternative was rejected because it missed relevant headers, did not anchor well in the main text, or reduced the useful document structure too much."
            decision_factors = [
                f"The deterministic reading found {deterministic_count} block(s).",
                f"The LLM reading found {llm_count} usable clause(s)/section(s).",
                f"Estimated review confidence: {confidence}%.",
            ]

        if model_name:
            rationale = f"{rationale} Model used: {model_name}."
            decision_factors.append(f"Model used in the review: {model_name}.")

        issue = OnboardingAmbiguityIssue(
            contract_id=contract.contract_id,
            issue_type="clause_segmentation_strategy",
            question=question,
            resolution_mode="auto",
            context_excerpt=contract.raw_text_preview[:220],
        )
        event = OnboardingDisambiguationEvent(
            contract_id=contract.contract_id,
            resolved_by="llm_guardrail",
            question=question,
            selected_option=selected_option,
            rejected_option=rejected_option,
            comparison_summary=comparison_summary,
            rationale=rationale,
            decision_factors=decision_factors,
            likely_sections=[clause.title for clause in contract.clauses[:5]],
        )
        return {"issue": issue, "event": event}

    def _apply_clause_guardrail(
        self,
        *,
        contract: ContractModelArtifact,
        source_text: str,
        provider: str,
        api_key: str,
        preferred_model: str | None,
    ) -> ContractModelArtifact:
        prompt = json.dumps(
            {
                "instruction": (
                    "Review the current clause segmentation and improve it only if you can do better. "
                    "Return strict JSON only. "
                    "Extract the ordered top-level contractual headers exactly as they appear in the main contract body. "
                    "Headers may be clause headings such as 'CLAUSULA ...' or numbered section headings such as '6. EXTINCAO:'. "
                    "Ignore annexes, confidentiality forms, signature blocks, page furniture, subsection numbering like 1.1, and repeated attachment content. "
                    "If the text is not really the body of a contract, return an empty headers list and document_kind='non_contract'. "
                    "Do not invent headers, do not paraphrase them, and only include headers that literally occur in the contract body. "
                    "Return keys confidence, warnings, headers, document_kind. "
                    "confidence must be a number between 0 and 1."
                ),
                "current_clause_count": len(contract.clauses),
                "current_headers": [clause.title for clause in contract.clauses[:50]],
                "contract_text": source_text[:50000],
            },
            ensure_ascii=False,
        )
        metadata = dict(contract.metadata)
        metadata["clause_guardrail_deterministic_count"] = len(contract.clauses)
        try:
            payload, model_name = self.answer_enhancer_service.generate_json(
                provider=provider,
                api_key=api_key,
                preferred_model=preferred_model,
                prompt=prompt,
            )
            parsed = json.loads(payload)
            document_kind = self._clean_text(str(parsed.get("document_kind", ""))).lower()
            candidate_headers = [
                self._clean_text(str(item))
                for item in parsed.get("headers", [])
                if self._clean_text(str(item))
            ]
            llm_clauses = self._segment_text_by_headers(source_text, candidate_headers)
            confidence = self._normalize_confidence(parsed.get("confidence"))
            warning_text = self._summarize_guardrail_warnings(parsed.get("warnings", []))

            if document_kind == "non_contract" and len(contract.clauses) <= 3:
                metadata["clause_detection_strategy"] = "llm_non_contract"
                metadata["clause_guardrail_status"] = "accepted"
                metadata["clause_guardrail_selected_strategy"] = "llm"
                metadata["clause_guardrail_confidence"] = int(confidence * 100)
                metadata["clause_guardrail_header_count"] = 0
                metadata["clause_guardrail_model"] = model_name
                metadata["document_assessment"] = "non_contract_body"
                metadata["clause_count"] = 0
                metadata["clause_guardrail_warning"] = (
                    warning_text
                    or "The LLM review concluded that the file does not contain a usable contractual body for initial segmentation."
                )
                return contract.model_copy(update={"clauses": [], "metadata": metadata})

            if self._should_accept_llm_clauses(
                deterministic_clauses=contract.clauses,
                llm_clauses=llm_clauses,
                source_text=source_text,
                confidence=confidence,
            ):
                metadata["clause_detection_strategy"] = "regex_llm_guardrail"
                metadata["clause_guardrail_status"] = "accepted" if confidence >= 0.7 else "accepted_low_confidence"
                metadata["clause_guardrail_selected_strategy"] = "llm"
                metadata["clause_guardrail_confidence"] = int(confidence * 100)
                metadata["clause_guardrail_header_count"] = len(llm_clauses)
                metadata["clause_guardrail_model"] = model_name
                metadata["clause_count"] = len(llm_clauses)
                if warning_text and confidence < 0.7:
                    metadata["clause_guardrail_warning"] = warning_text
                else:
                    metadata.pop("clause_guardrail_warning", None)
                return contract.model_copy(update={"clauses": llm_clauses, "metadata": metadata})

            metadata["clause_detection_strategy"] = "regex_only"
            metadata["clause_guardrail_status"] = "rejected"
            metadata["clause_guardrail_selected_strategy"] = "deterministic"
            metadata["clause_guardrail_confidence"] = int(confidence * 100)
            metadata["clause_guardrail_model"] = model_name
            if warning_text:
                if "prioritized the main clauses" in warning_text.lower():
                    warning_text = "The LLM suggested focusing only on the main clauses, but the proposal did not have enough anchoring to replace the initial segmentation."
                metadata["clause_guardrail_warning"] = warning_text
            return contract.model_copy(update={"metadata": metadata})
        except Exception as error:
            metadata["clause_detection_strategy"] = "regex_only"
            metadata["clause_guardrail_status"] = "rejected"
            metadata["clause_guardrail_selected_strategy"] = "deterministic"
            metadata["clause_guardrail_warning"] = self._clean_text(str(error))[:220]
            return contract.model_copy(update={"metadata": metadata})

    def _generate_llm_clause_facts(
        self,
        *,
        contract: ContractModelArtifact,
        provider: str,
        api_key: str,
        preferred_model: str | None,
    ) -> list[dict[str, str]]:
        prompt = json.dumps(
            {
                "instruction": (
                    "Return strict JSON only with key facts. "
                    "Extract grounded clause-level facts from the provided contract clauses. "
                    "Use only existing clause_id values. "
                    "Each fact must contain clause_id, fact_type, value. "
                    "fact_type must be short snake_case. "
                    "Prefer semantically meaningful fact types such as object_description, payment_terms, confidentiality_duty, data_protection_rule, subcontracting_rule, term_definition, penalty_rule, guarantee_rule. "
                    "Prefer obligations, permissions, prohibitions, deadlines, prices, confidentiality duties, data protection duties, subcontracting rules, penalties, guarantees and termination rules. "
                    "Do not invent clauses or conclusions. "
                    "Keep at most 3 facts per clause and at most 48 facts total."
                ),
                "contract_id": contract.contract_id,
                "clauses": [
                    {
                        "clause_id": clause.clause_id,
                        "title": clause.title,
                        "text": clause.text[:1800],
                        "semantic_hints": self._infer_clause_semantic_hints(clause),
                    }
                    for clause in contract.clauses[:36]
                ],
            },
            ensure_ascii=False,
        )
        try:
            payload, _model = self.answer_enhancer_service.generate_json(
                provider=provider,
                api_key=api_key,
                preferred_model=preferred_model,
                prompt=prompt,
            )
            parsed = json.loads(payload)
            clause_ids = {clause.clause_id for clause in contract.clauses}
            accepted: list[dict[str, str]] = []
            per_clause_count: dict[str, int] = {}
            for item in parsed.get("facts", []):
                clause_id = self._clean_text(str(item.get("clause_id", "")))
                fact_type = self._slugify_fact_type(str(item.get("fact_type", "")))
                value = self._clean_text(str(item.get("value", "")))
                if not clause_id or clause_id not in clause_ids or not fact_type or not value:
                    continue
                current = per_clause_count.get(clause_id, 0)
                if current >= 3 or len(accepted) >= 48:
                    continue
                per_clause_count[clause_id] = current + 1
                accepted.append(
                    {
                        "clause_id": clause_id,
                        "fact_type": fact_type,
                        "value": value[:400],
                        "source": "llm_guardrail",
                    }
                )
            return accepted
        except Exception:
            return []

    def _generate_rule_based_clause_facts(self, contract: ContractModelArtifact) -> list[dict[str, str]]:
        facts: list[dict[str, str]] = []
        for clause in contract.clauses:
            hints = self._infer_clause_semantic_hints(clause)
            for hint in hints[:2]:
                facts.append({"clause_id": clause.clause_id, "fact_type": "clause_theme", "value": hint, "source": "rule_based"})
        return facts

    def _merge_clause_facts(
        self,
        rule_based_clause_facts: list[dict[str, str]],
        llm_clause_facts: list[dict[str, str]],
    ) -> list[dict[str, str]]:
        merged: list[dict[str, str]] = []
        seen: set[tuple[str, str, str]] = set()
        for item in [*rule_based_clause_facts, *llm_clause_facts]:
            clause_id = self._clean_text(str(item.get("clause_id", "")))
            fact_type = self._slugify_fact_type(str(item.get("fact_type", "")))
            value = self._clean_text(str(item.get("value", "")))
            key = (clause_id, fact_type, value.lower())
            if not clause_id or not fact_type or not value or key in seen:
                continue
            seen.add(key)
            merged.append(
                {
                    "clause_id": clause_id,
                    "fact_type": fact_type,
                    "value": value[:400],
                    "source": self._clean_text(str(item.get("source", "derived"))) or "derived",
                }
            )
        return merged

    def _should_accept_llm_clauses(
        self,
        *,
        deterministic_clauses: list[ClauseArtifact],
        llm_clauses: list[ClauseArtifact],
        source_text: str,
        confidence: float,
    ) -> bool:
        if len(llm_clauses) < 2:
            return False
        if len(deterministic_clauses) == 1 and deterministic_clauses[0].clause_id == "document_body":
            return True
        if confidence >= 0.45 and len(llm_clauses) >= max(4, int(len(deterministic_clauses) * 0.3)):
            return True
        if len(llm_clauses) + 6 < len(deterministic_clauses):
            return False
        covered_chars = sum(len(clause.text) for clause in llm_clauses)
        minimum_coverage = max(1200, int(len(source_text) * 0.22))
        return covered_chars >= minimum_coverage and confidence >= 0.35

    def _segment_text_by_headers(self, source_text: str, headers: list[str]) -> list[ClauseArtifact]:
        cleaned_headers: list[str] = []
        for header in headers:
            normalized = self._clean_text(header)
            if not normalized:
                continue
            if not self._looks_like_contract_header(normalized.upper()):
                continue
            if normalized not in cleaned_headers:
                cleaned_headers.append(normalized)

        positions: list[tuple[int, str]] = []
        search_from = 0
        for header in cleaned_headers:
            index = source_text.find(header, search_from)
            if index == -1:
                pattern = re.escape(header).replace(r"\ ", r"\s+")
                match = re.search(pattern, source_text[search_from:], flags=re.IGNORECASE)
                if match is None:
                    continue
                index = search_from + match.start()
            positions.append((index, header))
            search_from = index + len(header)

        if len(positions) < 2:
            return []

        clauses: list[ClauseArtifact] = []
        for current_index, (start, title) in enumerate(positions):
            end = positions[current_index + 1][0] if current_index + 1 < len(positions) else len(source_text)
            body = source_text[start:end].strip()
            clauses.append(
                ClauseArtifact(
                    clause_id=self._slugify_clause_title(title),
                    title=title,
                    text=body[:8000],
                    evidence_excerpt=body[:280],
                )
            )
        return clauses

    def _build_contract_prolog(
        self,
        contract: ContractModelArtifact,
        llm_clause_facts: list[dict[str, str]] | None = None,
        extra_ontology_lines: list[str] | None = None,
    ) -> str:
        def escape_prolog(value: object) -> str:
            return str(value).replace("\\", "\\\\").replace("'", "\\'")

        metadata_lines = [
            f"contract_metadata('{escape_prolog(contract.contract_id)}', '{escape_prolog(key)}', '{escape_prolog(value)}')."
            for key, value in sorted(contract.metadata.items())
        ]
        clause_lines = [
            f"contract_clause('{escape_prolog(contract.contract_id)}', '{escape_prolog(clause.clause_id)}', '{escape_prolog(clause.title)}', '{escape_prolog(clause.text)}')."
            for clause in contract.clauses
        ]
        clause_order_lines = [
            f"contract_clause_order('{escape_prolog(contract.contract_id)}', '{escape_prolog(clause.clause_id)}', {index})."
            for index, clause in enumerate(contract.clauses, start=1)
        ]
        clause_fact_lines = [
            f"contract_clause_fact('{escape_prolog(contract.contract_id)}', '{escape_prolog(item['clause_id'])}', '{escape_prolog(item['fact_type'])}', '{escape_prolog(item['value'])}', '{escape_prolog(item.get('source', 'derived'))}')."
            for item in (llm_clause_facts or [])
        ]
        ontology_lines = self._try_build_ontology_context(contract)
        if extra_ontology_lines:
            ontology_lines = [*ontology_lines, *extra_ontology_lines]
        parts = [
            "% Contract model generated by execute_onboarding",
            f"contract('{escape_prolog(contract.contract_id)}').",
            *metadata_lines,
            *clause_lines,
            *clause_order_lines,
            *clause_fact_lines,
            *ontology_lines,
        ]
        return "\n".join(parts) + "\n"

    def _try_build_ontology_context(self, contract: ContractModelArtifact) -> list[str]:
        """Add ontology context facts to the contract Prolog. Returns [] on any failure.

        Instance-specific enrichment (e.g. typed role relations) is injected
        separately via the ``contract_role_extractor`` Box hook and merged by
        ``_build_contract_prolog`` — this method stays domain-agnostic.
        """
        try:
            from koa.services.ontology_prolog_exporter import build_contract_ontology_context
            return build_contract_ontology_context(contract)
        except Exception:
            return []

    def _normalize_confidence(self, value) -> float:
        try:
            confidence = float(value)
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(confidence, 1.0))

    def _clean_text(self, value: str) -> str:
        return re.sub(r"\s+", " ", value or "").strip()

    def _summarize_guardrail_warnings(self, warnings: list[object]) -> str:
        normalized_items = [self._clean_text(str(item)) for item in warnings if self._clean_text(str(item))]
        if not normalized_items:
            return ""
        joined = " ".join(normalized_items).lower()
        if "annex" in joined or "anexo" in joined:
            return "The LLM review prioritized the main contract clauses and ignored annexes and auxiliary blocks."
        if "subsection" in joined or "11.1" in joined or "top-level" in joined:
            return "The LLM review considered only top-level clauses and ignored internal subsections."
        return self._truncate_warning(" ".join(normalized_items))

    def _truncate_warning(self, text: str, limit: int = 180) -> str:
        normalized = self._clean_text(text)
        if len(normalized) <= limit:
            return normalized
        return f"{normalized[:limit].rstrip()}..."

    def _looks_like_contract_header(self, normalized_upper: str) -> bool:
        if normalized_upper.startswith("CL") and "USULA" in normalized_upper:
            return True
        return bool(re.match(r"^(?:[1-9]|1[0-9]|2[0-9])\.\s+[A-ZÀ-Ý]", normalized_upper))

    def _slugify_clause_title(self, value: str) -> str:
        candidate = "".join(character.lower() if character.isalnum() else "_" for character in value)
        while "__" in candidate:
            candidate = candidate.replace("__", "_")
        return candidate.strip("_")[:140]

    def _slugify_fact_type(self, value: str) -> str:
        candidate = "".join(character.lower() if character.isalnum() else "_" for character in value or "")
        while "__" in candidate:
            candidate = candidate.replace("__", "_")
        return candidate.strip("_")[:80]

    def _infer_clause_semantic_hints(self, clause: ClauseArtifact) -> list[str]:
        text = f"{clause.title} {clause.text}".lower()
        hints: list[str] = []
        hint_rules = [
            ("objeto" in text, "contract object"),
            ("vigencia" in text or "prazo" in text, "term and duration"),
            ("service levels" in text or "sla" in text or "nivel de servico" in text, "service levels"),
            ("preco" in text or "r$" in text, "price and financial composition"),
            ("pagamento" in text or "documento fiscal" in text, "payment rules"),
            ("equilibrio economico" in text or "reajuste" in text, "economic-financial balance"),
            ("risk matrix" in text or "risco" in text, "risk matrix"),
            ("garantia" in text, "contractual guarantee"),
            ("obrigacoes do contratado" in text, "contractor obligations"),
            ("conduta etica" in text or "anticorrup" in text, "integrity and ethical conduct"),
            ("sigilo" in text or "confidencial" in text, "secrecy and confidentiality"),
            ("dados pessoais" in text or "lgpd" in text, "personal data protection"),
            ("subcontrat" in text or "cessao" in text or "sucessao" in text, "subcontracting, assignment, or succession"),
            ("penalidade" in text or "multa" in text or "advertencia" in text, "penalties"),
            ("extincao" in text or "rescis" in text, "contract termination"),
            ("foro" in text, "forum and dispute resolution"),
            ("disposicoes finais" in text, "final provisions"),
        ]
        for matches, label in hint_rules:
            if matches and label not in hints:
                hints.append(label)
        return hints[:4]

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: "OnboardingRequest") -> "OnboardingJobResponse":
        from koa.features.generate_ontology_bootstrap.schemas import GenerateOntologyBootstrapJobResponse
        from koa.core.io_utils import read_json

        box = PipelineBox()
        box.source_id = request.source_id
        box.file_paths = list(request.file_paths or [])
        if request.session_id:
            box.session_id = request.session_id
        box.onboarding_options.use_llm_disambiguation = request.use_llm_disambiguation
        box.onboarding_options.disambiguation_mode = request.disambiguation_mode
        box.onboarding_options.governed_mode = request.governed_mode
        if request.ontology_bootstrap_job_id:
            store = get_artifact_store()
            bp_data = store.load_by_job_id(request.ontology_bootstrap_job_id)
            if bp_data is not None:
                bootstrap_resp = GenerateOntologyBootstrapJobResponse.model_validate(bp_data)
                box.set_artifact("generate_ontology_bootstrap.response", bootstrap_resp)
                box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
            else:
                bootstrap_path = (
                    ARTIFACTS_DIR / "generate_ontology_bootstrap"
                    / request.ontology_bootstrap_job_id / "job.json"
                )
                if bootstrap_path.exists():
                    bootstrap_resp = GenerateOntologyBootstrapJobResponse.model_validate(
                        read_json(bootstrap_path)
                    )
                    box.set_artifact("generate_ontology_bootstrap.response", bootstrap_resp)
                    box.set_ref("ontology_bootstrap_job_id", request.ontology_bootstrap_job_id)
        self.execute(box)
        response = box.get_artifact(f"{self.artifact_prefix}.response")
        if not isinstance(response, OnboardingJobResponse):
            raise ValueError("Job did not produce an OnboardingJobResponse.")
        return response

    def get_job(self, job_id: str) -> "OnboardingJobResponse | None":
        from koa.core.io_utils import read_json
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return OnboardingJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return OnboardingJobResponse.model_validate(read_json(path, {}))

    def get_contract(self, job_id: str, contract_id: str) -> "ContractModelArtifact | None":
        from koa.core.io_utils import read_json
        path = self.jobs_dir / job_id / "contracts" / f"{contract_id}.json"
        if not path.exists():
            return None
        return ContractModelArtifact.model_validate(read_json(path, {}))

    def get_contract_detail(self, job_id: str, contract_id: str) -> "OnboardingContractDetailResponse | None":
        from koa.core.io_utils import read_json
        from koa.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact
        from koa.features.execute_onboarding.trust_support.schemas import TrustSupportArtifact

        job = self.get_job(job_id)
        if job is None:
            return None
        artifact = next((c for c in job.contracts if c.contract_id == contract_id), None)
        if artifact is None:
            return None
        contract = self.get_contract(job_id, contract_id)
        if contract is None:
            return None
        links_path = Path(artifact.source_links_path)
        trust_path = Path(artifact.trust_report_path)
        prolog_path = Path(artifact.contract_prolog_path)
        source_links = (
            SourceLinksArtifact.model_validate(read_json(links_path))
            if links_path.exists() else SourceLinksArtifact()
        )
        trust_report = (
            TrustSupportArtifact.model_validate(read_json(trust_path))
            if trust_path.exists() else TrustSupportArtifact()
        )
        contract_prolog = prolog_path.read_text(encoding="utf-8") if prolog_path.exists() else None
        return OnboardingContractDetailResponse(
            contract=contract,
            source_links=source_links,
            trust_report=trust_report,
            contract_prolog=contract_prolog,
            alignment_issues=job.alignment_issues,
            ambiguity_issues=[i for i in job.ambiguity_issues if i.contract_id == contract_id],
            disambiguation_events=[e for e in job.disambiguation_events if e.contract_id == contract_id],
        )
