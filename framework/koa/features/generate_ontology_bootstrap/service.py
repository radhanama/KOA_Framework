from datetime import datetime, timezone

from pathlib import Path
import re

from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from koa.features.generate_ontology_bootstrap.schemas import (
    GenerateOntologyBootstrapJobResponse,
    GoldContractCandidate,
    OntologyBootstrapSummary,
)


class GenerateOntologyBootstrapService:
    def __init__(self) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ontology_bootstrap")

    def get_job(self, job_id: str) -> GenerateOntologyBootstrapJobResponse | None:
        for filename in ("ontology_bootstrap.json", "job.json"):
            job_file = self.jobs_dir / job_id / filename
            payload = read_json(job_file, default=None)
            if payload is None:
                continue
            try:
                return GenerateOntologyBootstrapJobResponse.model_validate(payload)
            except Exception:
                summary_payload = payload.get("summary", {})
                return GenerateOntologyBootstrapJobResponse(
                    job_id=payload.get("job_id", job_id),
                    status="completed",
                    onboarding_job_id=payload["onboarding_job_id"],
                    base_ontology_id=payload["base_ontology_id"],
                    selected_gold_contract_ids=payload.get("selected_gold_contract_ids", []),
                    created_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    artifact_directory=str(job_file.parent),
                    ontology_bootstrap_path=str(job_file),
                    ontology_bootstrap_prolog_path=str(job_file.parent / "ontology_bootstrap.pl"),
                    selection_report_path=str(job_file.parent / "bootstrap_selection_report.json"),
                    selection_strategy=payload.get("selection_strategy", "coverage_and_diversity"),
                    base_ontology_name=payload.get("base_ontology_name", payload["base_ontology_id"]),
                    candidates=payload.get("candidates", []),
                    frozen_tbox_predicates=payload.get("frozen_tbox_predicates", []),
                    ontology_bootstrap_payload=payload.get("ontology_bootstrap_payload", payload),
                    ontology_bootstrap_prolog_content=payload.get("ontology_bootstrap_prolog_content", ""),
                    summary=summary_payload,
                    notes=payload.get("notes", []),
                )
        return None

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
    ) -> list[dict[str, object]]:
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
        canonical_merged_gold_model: dict[str, object],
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
        gold_contract_coverage: list[dict[str, object]],
    ) -> dict[str, object]:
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


# ── Module-level static API ───────────────────────────────────────────────


def get_job(job_id: str):
    """Static get_job: reads generated artifact files."""
    from datetime import datetime, timezone
    from koa.core.io_utils import ensure_directory, read_json
    from koa.core.paths import ARTIFACTS_DIR
    from koa.features.generate_ontology_bootstrap.schemas import (
        GenerateOntologyBootstrapJobResponse,
        OntologyBootstrapSummary,
    )
    from koa.core.artifact_store import get_artifact_store

    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateOntologyBootstrapJobResponse.model_validate(data)
    jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ontology_bootstrap")
    job_file = jobs_dir / job_id / "ontology_bootstrap.json"
    if not job_file.exists():
        return None
    payload = read_json(job_file, default={})
    selection_report_file = job_file.parent / "bootstrap_selection_report.json"
    selection_report = read_json(selection_report_file, default={})
    summary_data = payload.get("summary", {})
    base_ontology = payload.get("base_ontology", {})
    return GenerateOntologyBootstrapJobResponse(
        job_id=summary_data.get("job_id", job_id),
        status="completed",
        base_ontology_id=base_ontology.get("base_ontology_id", summary_data.get("base_ontology_id", "")),
        onboarding_job_id=summary_data.get("onboarding_job_id", ""),
        selected_gold_contract_ids=payload.get("selected_gold_contract_ids", []),
        created_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        artifact_directory=str(job_file.parent),
        ontology_bootstrap_path=str(job_file),
        ontology_bootstrap_prolog_path=str(job_file.parent / "ontology_bootstrap.pl"),
        selection_report_path=str(selection_report_file),
        selection_strategy=summary_data.get("selection_strategy", "coverage_and_diversity"),
        base_ontology_name=base_ontology.get("name", base_ontology.get("base_ontology_id", "")),
        candidates=payload.get("selected_candidates", []),
        frozen_tbox_predicates=payload.get("frozen_tbox_predicates", []),
        ontology_bootstrap_payload=payload,
        ontology_bootstrap_prolog_content="",
        summary=OntologyBootstrapSummary(
            bootstrap_id=summary_data.get("bootstrap_id", job_id),
            base_ontology_id=base_ontology.get("base_ontology_id", ""),
            selected_gold_contract_ids=payload.get("selected_gold_contract_ids", []),
            allowed_metadata_keys=payload.get("allowed_metadata_keys", []),
            allowed_fact_types=payload.get("allowed_fact_types", []),
        ),
        notes=payload.get("notes", []),
    )
