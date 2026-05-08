from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.io_utils import ensure_directory, read_json, write_json
from app.core.paths import ARTIFACTS_DIR
from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.service import ExecuteOnboardingService
from app.features.formal_ontology.service import FormalOntologyService
from app.features.generate_ontology_bootstrap.service import GenerateOntologyBootstrapService
from app.features.generate_ufo_projection.schemas import (
    GenerateUfoProjectionJobResponse,
    GenerateUfoProjectionRequest,
    UfoProjectionEntity,
    UfoProjectionRelation,
)


class GenerateUfoProjectionService:
    def __init__(
        self,
        execute_onboarding_service: ExecuteOnboardingService,
        generate_ontology_bootstrap_service: GenerateOntologyBootstrapService,
        formal_ontology_service: FormalOntologyService,
    ) -> None:
        self.execute_onboarding_service = execute_onboarding_service
        self.generate_ontology_bootstrap_service = generate_ontology_bootstrap_service
        self.formal_ontology_service = formal_ontology_service
        self.jobs_dir = ensure_directory(ARTIFACTS_DIR / "generate_ufo_projection")

    def start_job(self, payload: GenerateUfoProjectionRequest) -> GenerateUfoProjectionJobResponse:
        onboarding_job = self.execute_onboarding_service.get_job(payload.onboarding_job_id)
        if onboarding_job is None:
            raise ValueError(f"Onboarding job '{payload.onboarding_job_id}' was not found.")
        bootstrap_job = self.generate_ontology_bootstrap_service.get_job(
            payload.ontology_bootstrap_job_id
        )
        if bootstrap_job is None:
            raise ValueError(
                f"Ontology bootstrap job '{payload.ontology_bootstrap_job_id}' was not found."
            )
        base_ontology = self.formal_ontology_service.get_base_ontology(payload.base_ontology_id)
        if base_ontology is None:
            raise ValueError(f"Base ontology '{payload.base_ontology_id}' was not found.")

        entities: list[UfoProjectionEntity] = []
        relations: list[UfoProjectionRelation] = []
        for contract in onboarding_job.contracts:
            model = ContractModelArtifact.model_validate(
                read_json(Path(contract.contract_model_path), default={})
            )
            contract_entities, contract_relations = self._project_contract(model)
            entities.extend(contract_entities)
            relations.extend(contract_relations)

        job_id = str(uuid4())
        created_at = datetime.now(timezone.utc)
        job_dir = ensure_directory(self.jobs_dir / job_id)
        projection_json_path = job_dir / "ufo_projection.json"
        projection_prolog_path = job_dir / "ufo_projection.pl"
        mapping_report_path = job_dir / "ufo_mapping_report.json"

        notes = [
            "The UFO projection now materializes parties, roles, rights, duties, permissions, and service commitments in addition to contract relators and legal moments.",
            "This gives the framework a richer ontology population layer aligned with the thesis-level expectation of formal semantic construction.",
        ]
        projection_payload = {
            "base_ontology": base_ontology.record.model_dump(mode="json"),
            "entities": [entity.model_dump(mode="json") for entity in entities],
            "relations": [relation.model_dump(mode="json") for relation in relations],
            "notes": notes,
        }
        write_json(projection_json_path, projection_payload)
        prolog_content = self._build_prolog(entities, relations)
        projection_prolog_path.write_text(prolog_content, encoding="utf-8")
        mapping_report = {
            "entity_count": len(entities),
            "relation_count": len(relations),
            "base_ontology_id": payload.base_ontology_id,
            "bootstrap_job_id": payload.ontology_bootstrap_job_id,
            "entity_type_breakdown": self._count_entities(entities),
            "relation_type_breakdown": self._count_relations(relations),
        }
        write_json(mapping_report_path, mapping_report)

        response = GenerateUfoProjectionJobResponse(
            job_id=job_id,
            status="completed",
            onboarding_job_id=payload.onboarding_job_id,
            ontology_bootstrap_job_id=payload.ontology_bootstrap_job_id,
            base_ontology_id=payload.base_ontology_id,
            created_at=created_at,
            completed_at=datetime.now(timezone.utc),
            artifact_directory=str(job_dir),
            ufo_projection_path=str(projection_json_path),
            ufo_projection_prolog_path=str(projection_prolog_path),
            mapping_report_path=str(mapping_report_path),
            entity_count=len(entities),
            entities=entities,
            relations=relations,
            mapping_report=mapping_report,
            ufo_projection_prolog_content=prolog_content,
            notes=notes,
        )
        write_json(job_dir / "job.json", response.model_dump(mode="json"))
        return response

    def get_job(self, job_id: str) -> GenerateUfoProjectionJobResponse | None:
        payload = read_json(self.jobs_dir / job_id / "job.json", default=None)
        if payload is None:
            return None
        return GenerateUfoProjectionJobResponse.model_validate(payload)

    def _project_contract(
        self,
        model: ContractModelArtifact,
    ) -> tuple[list[UfoProjectionEntity], list[UfoProjectionRelation]]:
        entities: list[UfoProjectionEntity] = []
        relations: list[UfoProjectionRelation] = []
        contract_relator_id = f"{model.contract_id}:contract_relator"
        bndes_agent_id = f"{model.contract_id}:bndes_agent"
        provider_agent_id = f"{model.contract_id}:provider_agent"
        bndes_role_id = f"{model.contract_id}:customer_role"
        provider_role_id = f"{model.contract_id}:provider_role"

        entities.extend(
            [
                UfoProjectionEntity(
                    entity_id=contract_relator_id,
                    entity_type="legal_relator",
                    source_contract_id=model.contract_id,
                    attributes={
                        "metadata_keys": list(model.metadata.keys()),
                        "clause_count": len(model.clauses),
                    },
                ),
                UfoProjectionEntity(
                    entity_id=bndes_agent_id,
                    entity_type="agent",
                    source_contract_id=model.contract_id,
                    attributes={"label": "BNDES"},
                ),
                UfoProjectionEntity(
                    entity_id=provider_agent_id,
                    entity_type="agent",
                    source_contract_id=model.contract_id,
                    attributes={"label": "Provider or contractor"},
                ),
                UfoProjectionEntity(
                    entity_id=bndes_role_id,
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
                self._relation("bears_role", bndes_agent_id, bndes_role_id, model.contract_id),
                self._relation("bears_role", provider_agent_id, provider_role_id, model.contract_id),
                self._relation("participates_in", bndes_role_id, contract_relator_id, model.contract_id),
                self._relation("participates_in", provider_role_id, contract_relator_id, model.contract_id),
            ]
        )

        for clause in model.clauses[:18]:
            clause_title_lower = clause.title.lower()
            legal_moment_id = f"{model.contract_id}:{clause.clause_id}:legal_moment"
            entities.append(
                UfoProjectionEntity(
                    entity_id=legal_moment_id,
                    entity_type="legal_moment",
                    source_contract_id=model.contract_id,
                    source_clause_id=clause.clause_id,
                    attributes={
                        "title": clause.title,
                        "excerpt": clause.evidence_excerpt[:240],
                    },
                )
            )
            relations.append(
                self._relation(
                    "creates_legal_moment",
                    contract_relator_id,
                    legal_moment_id,
                    model.contract_id,
                    clause_id=clause.clause_id,
                    rationale="Each top-level contractual clause is projected as a legal moment tied to the contract relator.",
                )
            )

            derived_entities, derived_relations = self._derive_clause_ufo_entities(
                model.contract_id,
                clause.clause_id,
                clause.title,
                clause.text,
                legal_moment_id,
                bndes_role_id,
                provider_role_id,
            )
            entities.extend(derived_entities)
            relations.extend(derived_relations)

        return entities, relations

    def _derive_clause_ufo_entities(
        self,
        contract_id: str,
        clause_id: str,
        title: str,
        text: str,
        legal_moment_id: str,
        bndes_role_id: str,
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
                self._relation(
                    "specializes_legal_moment",
                    entity_id,
                    legal_moment_id,
                    contract_id,
                    clause_id=clause_id,
                    rationale=f"The clause '{title}' specializes the broader legal moment.",
                )
            )
            relations.append(
                self._relation(
                    relation_type,
                    target_role_id,
                    entity_id,
                    contract_id,
                    clause_id=clause_id,
                )
            )

        if any(token in title_lower for token in ("obligation", "duty", "obrig")):
            add_entity("duty", title, provider_role_id, "bears_duty")
        if any(token in title_lower for token in ("payment", "price", "penalt", "garant")):
            add_entity("service_commitment", title, provider_role_id, "assumes_commitment")
        if any(token in title_lower for token in ("confid", "sigilo", "lgpd", "dados")):
            add_entity("duty", title, provider_role_id, "bears_duty")
            add_entity("protected_asset", "Protected information asset", bndes_role_id, "protects_asset")
        if any(token in title_lower for token in ("audit", "inspection", "fiscaliza", "verific")):
            add_entity("right", title, bndes_role_id, "holds_right")
        if any(token in title_lower for token in ("subcontrat", "cess", "succession", "transfer")):
            add_entity("permission", title, provider_role_id, "holds_permission")
        if any(token in title_lower for token in ("termination", "extinc", "rescis")):
            add_entity("power", title, bndes_role_id, "holds_power")
        if any(token in text_lower for token in ("must", "shall", "dever", "obrig")) and not any(
            entity.entity_type == "duty" for entity in entities
        ):
            add_entity("duty", title, provider_role_id, "bears_duty")

        return entities, relations

    def _relation(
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

    def _build_prolog(
        self,
        entities: list[UfoProjectionEntity],
        relations: list[UfoProjectionRelation],
    ) -> str:
        def escape_prolog(value: object) -> str:
            return str(value).replace("\\", "\\\\").replace("'", "\\'")

        entity_lines = [
            f"ufo_entity('{escape_prolog(entity.entity_id)}', '{escape_prolog(entity.entity_type)}', '{escape_prolog(entity.source_contract_id)}')."
            for entity in entities
        ]
        relation_lines = [
            (
                f"ufo_relation('{escape_prolog(relation.relation_id)}', "
                f"'{escape_prolog(relation.relation_type)}', "
                f"'{escape_prolog(relation.source_entity_id)}', "
                f"'{escape_prolog(relation.target_entity_id)}')."
            )
            for relation in relations
        ]
        return "% UFO projection generated by the v3 framework\n" + "\n".join(entity_lines + relation_lines) + "\n"

    def _count_entities(self, entities: list[UfoProjectionEntity]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for entity in entities:
            counts[entity.entity_type] = counts.get(entity.entity_type, 0) + 1
        return counts

    def _count_relations(self, relations: list[UfoProjectionRelation]) -> dict[str, int]:
        counts: dict[str, int] = {}
        for relation in relations:
            counts[relation.relation_type] = counts.get(relation.relation_type, 0) + 1
        return counts
