from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from koa.core.artifact_store import get_artifact_store
from koa.core.io_utils import ensure_directory, read_json, write_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from koa.features.formal_ontology.service import FormalOntologyService
from koa.features.generate_ontology_bootstrap.schemas import (
    GenerateOntologyBootstrapJobResponse,
    GenerateOntologyBootstrapRequest,
    GoldContractCandidate,
    OntologyBootstrapSummary,
    SelectionStrategy,
)
from koa.workflows.pipeline import JobMetadata, PipelineBox, PipelineJob


class GenerateOntologyBootstrapJob(PipelineJob):
    JOB_METADATA = JobMetadata(
        slug="generate_ontology_bootstrap",
        label="Ontology bootstrap",
        summary="Automatic gold selection and case-specific TBox freezing.",
        role="formal",
    )

    def __init__(self) -> None:
        super().__init__("generate_ontology_bootstrap")
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ontology_bootstrap")

    @property
    def formal_ontology_service(self) -> FormalOntologyService:
        from koa.factories import get_formal_ontology_service
        return get_formal_ontology_service()

    def validate(self, box: PipelineBox) -> bool:
        return bool(
            box.upstream_jobs.get("execute_onboarding")
            or box.get_ref("onboarding_job_id")
        )

    def execute(self, box: PipelineBox) -> PipelineBox:
        onboarding_job = box.get_artifact("execute_onboarding.response")
        if onboarding_job is None:
            raise ValueError("execute_onboarding.response not found in box.")

        # The base ontology is an optional semantic anchor used by contract-based
        # cases (e.g. BNDES). Case-agnostic cases such as academic productions
        # leave base_ontology_id empty; the bootstrap then proceeds from the
        # onboarding gold records alone, with no base-ontology record.
        base_ontology = None
        base_ontology_id = box.bootstrap_options.base_ontology_id
        if base_ontology_id:
            base_ontology = self.formal_ontology_service.get_base_ontology(base_ontology_id)
            if base_ontology is None:
                raise ValueError(f"Base ontology '{base_ontology_id}' was not found.")

        contract_models = [
            ContractModelArtifact.model_validate(
                read_json(Path(contract.contract_model_path), default={})
            )
            for contract in onboarding_job.contracts
        ]
        contract_artifacts_by_id = {contract.contract_id: contract for contract in onboarding_job.contracts}
        selection_strategy: SelectionStrategy = box.bootstrap_options.selection_strategy  # type: ignore[assignment]
        max_gold_contracts = box.bootstrap_options.max_gold_contracts

        candidates = self._rank_contracts(contract_models)
        selected = candidates[: max(1, min(max_gold_contracts, len(candidates)))]
        selected_models = [
            model for model in contract_models if model.contract_id in {item.contract_id for item in selected}
        ]
        selected_artifacts = [
            contract_artifacts_by_id[item.contract_id]
            for item in selected
            if item.contract_id in contract_artifacts_by_id
        ]

        allowed_metadata_keys = sorted(
            {
                str(key)
                for model in selected_models
                for key in model.metadata.keys()
            }
        )
        gold_contract_coverage = self._build_gold_contract_coverage(selected_models, selected_artifacts)
        allowed_fact_types = sorted(
            {
                str(fact_type)
                for coverage in gold_contract_coverage
                for fact_type in (
                    list(coverage["clause_title_fact_types"])
                    + list(coverage["clause_fact_types"])
                )
                if str(fact_type).strip()
            }
        )
        canonical_merged_gold_model = self._build_canonical_merged_gold_model(
            selected_models=selected_models,
            gold_contract_coverage=gold_contract_coverage,
        )

        job_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        bootstrap_json_path = job_dir / "ontology_bootstrap.json"
        bootstrap_prolog_path = job_dir / "ontology_bootstrap.pl"
        selection_report_path = job_dir / "bootstrap_selection_report.json"

        onboarding_job_id = str(
            box.upstream_jobs.get("execute_onboarding")
            or box.get_ref("onboarding_job_id", "")
        )
        summary = OntologyBootstrapSummary(
            bootstrap_id=job_id,
            base_ontology_id=base_ontology_id,
            selected_gold_contract_ids=[item.contract_id for item in selected],
            allowed_metadata_keys=allowed_metadata_keys,
            allowed_fact_types=allowed_fact_types,
            canonical_entity_labels=list(canonical_merged_gold_model.get("canonical_entity_labels", [])),  # type: ignore[arg-type]
            canonical_relation_types=list(canonical_merged_gold_model.get("canonical_relation_types", [])),  # type: ignore[arg-type]
            canonical_condition_predicates=list(canonical_merged_gold_model.get("canonical_condition_predicates", [])),  # type: ignore[arg-type]
        )
        frozen_tbox_predicates = [
            "bootstrap_id/1", "base_ontology_id/1", "selected_gold_contract/1",
            "allowed_metadata_key/1", "allowed_fact_type/1", "canonical_entity_label/1",
            "canonical_relation_type/1", "canonical_condition_predicate/1",
        ]
        notes = [
            "The bootstrap freezes a case-specific ontology vocabulary inferred from automatically selected gold contracts.",
            "The resulting JSON and Prolog artifacts are reused by the governed onboarding and formal stages.",
        ]
        bootstrap_payload = {
            "summary": summary.model_dump(mode="json"),
            "base_ontology": base_ontology.record.model_dump(mode="json") if base_ontology else {},
            "selected_candidates": [item.model_dump(mode="json") for item in selected],
            "selected_gold_contract_ids": [item.contract_id for item in selected],
            "allowed_metadata_keys": allowed_metadata_keys,
            "allowed_fact_types": allowed_fact_types,
            "canonical_merged_gold_model": canonical_merged_gold_model,
            "gold_contract_coverage": gold_contract_coverage,
            "frozen_tbox_predicates": frozen_tbox_predicates,
            "bootstrap_policy": {
                "gold_contracts_seed_the_vocabulary": True,
                "governed_onboarding_should_preserve_gold_contract_semantics": True,
                "alignment_outside_bootstrap_means_review_needed_not_fact_loss": True,
                "canonical_gold_model_should_be_used_as_case_semantic_baseline": True,
            },
            "notes": notes,
        }
        write_json(bootstrap_json_path, bootstrap_payload)
        prolog_content = self._build_prolog(
            summary, allowed_metadata_keys, allowed_fact_types, canonical_merged_gold_model
        )
        bootstrap_prolog_path.write_text(prolog_content, encoding="utf-8")
        write_json(
            selection_report_path,
            {
                "strategy": selection_strategy,
                "candidates": [item.model_dump(mode="json") for item in candidates],
                "selected_gold_contract_ids": [item.contract_id for item in selected],
            },
        )

        response = GenerateOntologyBootstrapJobResponse(
            job_id=job_id,
            status="completed",
            onboarding_job_id=onboarding_job_id,
            base_ontology_id=base_ontology_id,
            selected_gold_contract_ids=[item.contract_id for item in selected],
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            ontology_bootstrap_path=str(bootstrap_json_path),
            ontology_bootstrap_prolog_path=str(bootstrap_prolog_path),
            selection_report_path=str(selection_report_path),
            selection_strategy=selection_strategy,
            base_ontology_name=base_ontology.record.name if base_ontology else "",
            candidates=candidates,
            frozen_tbox_predicates=frozen_tbox_predicates,
            ontology_bootstrap_payload=bootstrap_payload,
            ontology_bootstrap_prolog_content=prolog_content,
            summary=summary,
            notes=notes,
        )
        box.record_stage(
            self.job_name,
            job_id=response.job_id,
            artifact_directory=response.artifact_directory,
            response=response,
            ref_name="ontology_bootstrap_job_id",
        )
        box.set_artifact("generate_ontology_bootstrap.response", response)
        box.set_artifact("generate_ontology_bootstrap.job_id", response.job_id)
        box.set_artifact("generate_ontology_bootstrap.summary", response.summary)
        box.set_artifact("generate_ontology_bootstrap.artifact_directory", response.artifact_directory)
        return box

    def _rank_contracts(self, models: list[ContractModelArtifact]) -> list[GoldContractCandidate]:
        scored: list[GoldContractCandidate] = []
        for model in models:
            metadata_score = len(model.metadata)
            clause_score = len(model.clauses) * 2
            text_score = min(model.text_length / 1000, 10)
            score = round(metadata_score + clause_score + text_score, 2)
            scored.append(
                GoldContractCandidate(
                    contract_id=model.contract_id,
                    score=score,
                    reasons=[
                        f"{len(model.clauses)} clauses extracted",
                        f"{len(model.metadata)} metadata keys found",
                        f"text length {model.text_length}",
                    ],
                )
            )
        return sorted(scored, key=lambda item: item.score, reverse=True)

    def _normalize_fact_type(self, value: str) -> str:
        cleaned = "".join(character.lower() if character.isalnum() else "_" for character in value)
        while "__" in cleaned:
            cleaned = cleaned.replace("__", "_")
        return cleaned.strip("_")

    def _build_gold_contract_coverage(
        self,
        selected_models: list[ContractModelArtifact],
        selected_artifacts: list[object],
    ) -> list[dict[str, Any]]:
        artifact_by_id = {
            getattr(artifact, "contract_id", ""): artifact
            for artifact in selected_artifacts
        }
        coverage: list[dict[str, object]] = []
        for model in selected_models:
            contract_artifact = artifact_by_id.get(model.contract_id)
            prolog_path = (
                Path(getattr(contract_artifact, "contract_prolog_path"))
                if contract_artifact and getattr(contract_artifact, "contract_prolog_path", None)
                else None
            )
            clause_fact_types = self._collect_clause_fact_types_from_prolog(prolog_path)
            clause_title_fact_types = sorted(
                {
                    self._normalize_fact_type(clause.title)
                    for clause in model.clauses
                    if self._normalize_fact_type(clause.title)
                }
            )
            coverage.append(
                {
                    "contract_id": model.contract_id,
                    "clause_count": len(model.clauses),
                    "metadata_keys": sorted(str(key) for key in model.metadata.keys()),
                    "clause_title_fact_types": clause_title_fact_types,
                    "clause_fact_types": clause_fact_types,
                }
            )
        return coverage

    def _collect_clause_fact_types_from_prolog(self, prolog_path: Path | None) -> list[str]:
        if prolog_path is None or not prolog_path.exists():
            return []
        content = prolog_path.read_text(encoding="utf-8", errors="replace")
        matches = re.findall(
            r"contract_clause_fact\(\s*'[^']*'\s*,\s*'[^']*'\s*,\s*'([^']+)'\s*,",
            content,
            flags=re.IGNORECASE,
        )
        return sorted({self._normalize_fact_type(item) for item in matches if self._normalize_fact_type(item)})

    def _build_prolog(
        self,
        summary: OntologyBootstrapSummary,
        allowed_metadata_keys: list[str],
        allowed_fact_types: list[str],
        canonical_merged_gold_model: dict[str, Any],
    ) -> str:
        def escape_prolog(value: object) -> str:
            return str(value).replace("\\", "\\\\").replace("'", "\\'")

        metadata_lines = "\n".join(
            f"allowed_metadata_key('{escape_prolog(key)}')." for key in allowed_metadata_keys
        )
        fact_lines = "\n".join(
            f"allowed_fact_type('{escape_prolog(fact_type)}')." for fact_type in allowed_fact_types
        )
        canonical_entity_lines = "\n".join(
            f"canonical_entity_label('{escape_prolog(item)}')."
            for item in canonical_merged_gold_model.get("canonical_entity_labels", [])
        )
        canonical_relation_lines = "\n".join(
            f"canonical_relation_type('{escape_prolog(item)}')."
            for item in canonical_merged_gold_model.get("canonical_relation_types", [])
        )
        canonical_condition_lines = "\n".join(
            f"canonical_condition_predicate('{escape_prolog(item)}')."
            for item in canonical_merged_gold_model.get("canonical_condition_predicates", [])
        )
        gold_lines = "\n".join(
            f"selected_gold_contract('{escape_prolog(contract_id)}')."
            for contract_id in summary.selected_gold_contract_ids
        )
        return (
            "% Ontology bootstrap generated by the v3 framework\n"
            f"bootstrap_id('{escape_prolog(summary.bootstrap_id)}').\n"
            f"base_ontology_id('{escape_prolog(summary.base_ontology_id)}').\n"
            f"{gold_lines}\n\n"
            "% Allowed keys\n"
            f"{metadata_lines}\n\n"
            "% Allowed fact types\n"
            f"{fact_lines}\n\n"
            "% Canonical merged-gold model\n"
            f"{canonical_entity_lines}\n"
            f"{canonical_relation_lines}\n"
            f"{canonical_condition_lines}\n"
        )

    def _build_canonical_merged_gold_model(
        self,
        *,
        selected_models: list[ContractModelArtifact],
        gold_contract_coverage: list[dict[str, Any]],
    ) -> dict[str, Any]:
        entity_labels = sorted(
            {
                self._normalize_phrase(str(label))
                for coverage in gold_contract_coverage
                for label in list(coverage.get("metadata_keys", [])) + list(coverage.get("clause_title_fact_types", []))
                if self._normalize_phrase(str(label))
            }
        )
        relation_types = sorted(
            {
                self._normalize_phrase(str(fact_type))
                for coverage in gold_contract_coverage
                for fact_type in coverage.get("clause_fact_types", [])
                if self._normalize_phrase(str(fact_type))
            }
        )
        condition_predicates = sorted(
            {
                self._normalize_phrase(str(fact_type))
                for model in selected_models
                for clause in model.clauses
                for fact_type in (
                    self._normalize_fact_type(clause.title),
                    *[
                        "requires_confidentiality_evidence"
                        if "confid" in clause.title.lower() or "sigilo" in clause.title.lower()
                        else "",
                        "requires_data_protection_evidence"
                        if "dados" in clause.title.lower() or "lgpd" in clause.title.lower()
                        else "",
                        "requires_subcontracting_rule"
                        if "subcontrat" in clause.title.lower() or "cess" in clause.title.lower()
                        else "",
                    ],
                )
                if self._normalize_phrase(str(fact_type))
            }
        )
        representative_clauses = [
            {
                "contract_id": model.contract_id,
                "clause_id": clause.clause_id,
                "title": clause.title,
                "theme": self._normalize_fact_type(clause.title),
            }
            for model in selected_models
            for clause in model.clauses[:6]
        ][:18]
        return {
            "selected_gold_contract_count": len(selected_models),
            "canonical_entity_labels": entity_labels[:40],
            "canonical_relation_types": relation_types[:40],
            "canonical_condition_predicates": condition_predicates[:40],
            "representative_clauses": representative_clauses,
        }

    def _normalize_phrase(self, value: str) -> str:
        cleaned = str(value).strip().lower().replace("__", "_")
        return cleaned.strip("_")

    # ── HTTP-compatible helpers ──────────────────────────────────────────────

    def start_job(self, request: GenerateOntologyBootstrapRequest) -> GenerateOntologyBootstrapJobResponse:
        from koa.features.execute_onboarding.schemas import OnboardingJobResponse

        store = get_artifact_store()
        data = store.load_by_job_id(request.onboarding_job_id)
        if data is not None:
            onboarding_resp = OnboardingJobResponse.model_validate(data)
        else:
            onboarding_path = ARTIFACTS_DIR / "execute_onboarding" / request.onboarding_job_id / "job.json"
            if not onboarding_path.exists():
                raise ValueError(f"Onboarding job '{request.onboarding_job_id}' not found.")
            onboarding_resp = OnboardingJobResponse.model_validate(read_json(onboarding_path, {}))
        box = PipelineBox()
        box.set_artifact("execute_onboarding.response", onboarding_resp)
        box.set_ref("structural_onboarding_job_id", request.onboarding_job_id)
        box.set_ref("onboarding_job_id", request.onboarding_job_id)
        box.bootstrap_options.base_ontology_id = request.base_ontology_id
        box.bootstrap_options.selection_strategy = request.selection_strategy  # type: ignore[assignment]
        box.bootstrap_options.max_gold_contracts = request.max_gold_contracts
        self.execute(box)
        response = box.get_artifact("generate_ontology_bootstrap.response")
        if not isinstance(response, GenerateOntologyBootstrapJobResponse):
            raise ValueError("Job did not produce a GenerateOntologyBootstrapJobResponse.")
        return response

    def get_job(self, job_id: str) -> GenerateOntologyBootstrapJobResponse | None:
        data = get_artifact_store().load_by_job_id(job_id)
        if data is not None:
            return GenerateOntologyBootstrapJobResponse.model_validate(data)
        path = self.jobs_dir / job_id / "job.json"
        if not path.exists():
            return None
        return GenerateOntologyBootstrapJobResponse.model_validate(read_json(path, {}))
