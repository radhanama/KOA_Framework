from __future__ import annotations

from datetime import datetime, timezone

from koa.core.io_utils import ensure_directory, read_json
from koa.core.paths import ARTIFACTS_DIR
from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from koa.features.generate_ufo_projection.schemas import (
    GenerateUfoProjectionJobResponse,
    UfoProjectionEntity,
    UfoProjectionRelation,
)


class GenerateUfoProjectionService:
    """Pure domain service: UFO projection algorithms.

    Pipeline orchestration and HTTP entry points live in GenerateUfoProjectionJob.
    """

    def __init__(self) -> None:
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ufo_projection")

    def get_job(self, job_id: str) -> GenerateUfoProjectionJobResponse | None:
        for filename in ("ufo_projection.json", "job.json"):
            job_file = self.jobs_dir / job_id / filename
            payload = read_json(job_file, default=None)
            if payload is None:
                continue
            try:
                return GenerateUfoProjectionJobResponse.model_validate(payload)
            except Exception:
                return GenerateUfoProjectionJobResponse(
                    job_id=payload.get("job_id", job_id),
                    status="completed",
                    onboarding_job_id=payload["onboarding_job_id"],
                    ontology_bootstrap_job_id=payload["ontology_bootstrap_job_id"],
                    base_ontology_id=payload.get("base_ontology_id", "ufo_service_contract_v2"),
                    created_at=datetime.now(timezone.utc),
                    completed_at=datetime.now(timezone.utc),
                    artifact_directory=str(job_file.parent),
                    ufo_projection_path=str(job_file),
                    ufo_projection_prolog_path=str(job_file.parent / "ufo_projection.pl"),
                    mapping_report_path=str(job_file.parent / "ufo_mapping_report.json"),
                    entity_count=len(payload.get("entities", [])),
                    entities=payload.get("entities", []),
                    relations=payload.get("relations", []),
                    mapping_report=payload.get("mapping_report", payload),
                    ufo_projection_prolog_content=payload.get("ufo_projection_prolog_content", ""),
                    notes=payload.get("notes", []),
                )
        return None

    def project_contract(
        self,
        model: ContractModelArtifact,
    ) -> tuple[list[UfoProjectionEntity], list[UfoProjectionRelation]]:
        entities: list[UfoProjectionEntity] = []
        relations: list[UfoProjectionRelation] = []
        contract_relator_id = f"{model.contract_id}:contract_relator"
        customer_agent_id = f"{model.contract_id}:customer_agent"
        provider_agent_id = f"{model.contract_id}:provider_agent"
        customer_role_id = f"{model.contract_id}:customer_role"
        provider_role_id = f"{model.contract_id}:provider_role"
        # ``customer_label`` defaults to a generic placeholder — projects can
        # provide a domain-specific label by subclassing or by passing it via
        # the Box (the framework reads it where available).
        customer_label = getattr(self, "customer_label", None) or "Customer organization"

        entities.extend(
            [
                UfoProjectionEntity(
                    entity_id=contract_relator_id,
                    entity_type="legal_relator",
                    source_contract_id=model.contract_id,
                    attributes={"metadata_keys": list(model.metadata.keys()), "clause_count": len(model.clauses)},
                ),
                UfoProjectionEntity(
                    entity_id=customer_agent_id,
                    entity_type="agent",
                    source_contract_id=model.contract_id,
                    attributes={"label": customer_label},
                ),
                UfoProjectionEntity(
                    entity_id=provider_agent_id,
                    entity_type="agent",
                    source_contract_id=model.contract_id,
                    attributes={"label": "Provider or contractor"},
                ),
                UfoProjectionEntity(
                    entity_id=customer_role_id,
                    entity_type="organizational_role",
                    source_contract_id=model.contract_id,
                    attributes={"label": "contracting_authority"},
                ),
                UfoProjectionEntity(
                    entity_id=provider_role_id,
                    entity_type="organizational_role",
                    source_contract_id=model.contract_id,
                    attributes={"label": "service_provider"},
                ),
            ]
        )
        relations.extend(
            [
                self.make_relation("bears_role", customer_agent_id, customer_role_id, model.contract_id),
                self.make_relation("bears_role", provider_agent_id, provider_role_id, model.contract_id),
                self.make_relation("participates_in", customer_role_id, contract_relator_id, model.contract_id),
                self.make_relation("participates_in", provider_role_id, contract_relator_id, model.contract_id),
            ]
        )

        for clause in model.clauses[:18]:
            legal_moment_id = f"{model.contract_id}:{clause.clause_id}:legal_moment"
            entities.append(
                UfoProjectionEntity(
                    entity_id=legal_moment_id,
                    entity_type="legal_moment",
                    source_contract_id=model.contract_id,
                    source_clause_id=clause.clause_id,
                    attributes={"title": clause.title, "excerpt": clause.evidence_excerpt[:240]},
                )
            )
            relations.append(
                self.make_relation(
                    "creates_legal_moment",
                    contract_relator_id,
                    legal_moment_id,
                    model.contract_id,
                    clause_id=clause.clause_id,
                    rationale="Each top-level contractual clause is projected as a legal moment tied to the contract relator.",
                )
            )
            derived_entities, derived_relations = self.derive_clause_ufo_entities(
                model.contract_id, clause.clause_id, clause.title, clause.text,
                legal_moment_id, customer_role_id, provider_role_id,
            )
            entities.extend(derived_entities)
            relations.extend(derived_relations)

        return entities, relations

    def derive_clause_ufo_entities(
        self,
        contract_id: str,
        clause_id: str,
        title: str,
        text: str,
        legal_moment_id: str,
        customer_role_id: str,
        provider_role_id: str,
    ) -> tuple[list[UfoProjectionEntity], list[UfoProjectionRelation]]:
        title_lower = title.lower()
        text_lower = text.lower()
        entities: list[UfoProjectionEntity] = []
        relations: list[UfoProjectionRelation] = []

        def add_entity(entity_type: str, label: str, target_role_id: str, relation_type: str) -> None:
            entity_id = f"{contract_id}:{clause_id}:{entity_type}:{len(entities) + 1}"
            entities.append(
                UfoProjectionEntity(
                    entity_id=entity_id,
                    entity_type=entity_type,
                    source_contract_id=contract_id,
                    source_clause_id=clause_id,
                    attributes={"label": label, "title": title},
                )
            )
            relations.append(
                self.make_relation("specializes_legal_moment", entity_id, legal_moment_id, contract_id,
                                   clause_id=clause_id, rationale=f"The clause '{title}' specializes the broader legal moment.")
            )
            relations.append(self.make_relation(relation_type, target_role_id, entity_id, contract_id, clause_id=clause_id))

        if any(token in title_lower for token in ("obligation", "duty", "obrig")):
            add_entity("duty", title, provider_role_id, "bears_duty")
        if any(token in title_lower for token in ("payment", "price", "penalt", "garant")):
            add_entity("service_commitment", title, provider_role_id, "assumes_commitment")
        if any(token in title_lower for token in ("confid", "sigilo", "lgpd", "dados")):
            add_entity("duty", title, provider_role_id, "bears_duty")
            add_entity("protected_asset", "Protected information asset", customer_role_id, "protects_asset")
        if any(token in title_lower for token in ("audit", "inspection", "fiscaliza", "verific")):
            add_entity("right", title, customer_role_id, "holds_right")
        if any(token in title_lower for token in ("subcontrat", "cess", "succession", "transfer")):
            add_entity("permission", title, provider_role_id, "holds_permission")
        if any(token in title_lower for token in ("termination", "extinc", "rescis")):
            add_entity("power", title, customer_role_id, "holds_power")
        if any(token in text_lower for token in ("must", "shall", "dever", "obrig")) and not any(
            entity.entity_type == "duty" for entity in entities
        ):
            add_entity("duty", title, provider_role_id, "bears_duty")

        return entities, relations

    def make_relation(
        self,
        relation_type: str,
        source_entity_id: str,
        target_entity_id: str,
        contract_id: str,
        clause_id: str | None = None,
        rationale: str | None = None,
    ) -> UfoProjectionRelation:
        return UfoProjectionRelation(
            relation_id=f"{contract_id}:{relation_type}:{source_entity_id}:{target_entity_id}",
            relation_type=relation_type,
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            source_contract_id=contract_id,
            source_clause_id=clause_id,
            rationale=rationale,
        )

    def build_prolog(self, entities: list[UfoProjectionEntity], relations: list[UfoProjectionRelation]) -> str:
        def escape_prolog(value: object) -> str:
            return str(value).replace("\\", "\\\\").replace("'", "\\'")

        entity_lines = [
            f"ufo_entity('{escape_prolog(e.entity_id)}', '{escape_prolog(e.entity_type)}', '{escape_prolog(e.source_contract_id)}')."
            for e in entities
        ]
        relation_lines = [
            (
                f"ufo_relation('{escape_prolog(r.relation_id)}', "
                f"'{escape_prolog(r.relation_type)}', "
                f"'{escape_prolog(r.source_entity_id)}', "
                f"'{escape_prolog(r.target_entity_id)}')."
            )
            for r in relations
        ]
        return "% UFO projection generated by the v3 framework\n" + "\n".join(entity_lines + relation_lines) + "\n"

    def count_entities(self, entities: list[UfoProjectionEntity]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for entity in entities:
            counts[entity.entity_type] = counts.get(entity.entity_type, 0) + 1
        return counts

    def count_relations(self, relations: list[UfoProjectionRelation]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for relation in relations:
            counts[relation.relation_type] = counts.get(relation.relation_type, 0) + 1
        return counts


# ── Module-level static API ───────────────────────────────────────────────


def get_job(job_id: str):
    """Static get_job: reads generated artifact files."""
    from datetime import datetime, timezone
    from koa.core.io_utils import ensure_directory, read_json
    from koa.core.paths import ARTIFACTS_DIR
    from koa.features.generate_ufo_projection.schemas import GenerateUfoProjectionJobResponse
    from koa.core.artifact_store import get_artifact_store

    data = get_artifact_store().load_by_job_id(job_id)
    if data is not None:
        return GenerateUfoProjectionJobResponse.model_validate(data)
    jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ufo_projection")
    for filename in ("ufo_projection.json", "job.json"):
        job_file = jobs_dir / job_id / filename
        payload = read_json(job_file, default=None)
        if payload is None:
            continue
        try:
            return GenerateUfoProjectionJobResponse.model_validate(payload)
        except Exception:
            return GenerateUfoProjectionJobResponse(
                job_id=payload.get("job_id", job_id),
                status="completed",
                base_ontology_id=payload.get("base_ontology_id", ""),
                onboarding_job_id=payload.get("onboarding_job_id", ""),
                ontology_bootstrap_job_id=payload.get("ontology_bootstrap_job_id", ""),
                created_at=datetime.now(timezone.utc),
                completed_at=datetime.now(timezone.utc),
                artifact_directory=str(job_file.parent),
                ufo_projection_path=str(job_file),
                ufo_projection_prolog_path=str(job_file.parent / "ufo_projection.pl"),
                mapping_report_path=str(job_file.parent / "ufo_mapping_report.json"),
                entity_count=len(payload.get("entities", [])),
                entities=payload.get("entities", []),
                relations=payload.get("relations", []),
                mapping_report=payload.get("mapping_report", {}),
                ufo_projection_prolog_content=payload.get("prolog_content", ""),
                notes=payload.get("notes", []),
            )
    return None
