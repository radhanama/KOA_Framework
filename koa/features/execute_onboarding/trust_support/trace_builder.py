from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from koa.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact
from koa.features.execute_onboarding.trust_support.provenance import ProvenanceBuilder
from koa.features.execute_onboarding.trust_support.schemas import TrustSupportArtifact


class TraceBuilder:
    def __init__(self) -> None:
        self.provenance_builder = ProvenanceBuilder()

    def build(self, contract: ContractModelArtifact, source_links: SourceLinksArtifact) -> TrustSupportArtifact:
        warnings: list[str] = []
        if len(contract.clauses) == 1 and contract.clauses[0].clause_id == "document_body":
            warnings.append("The system could not identify clause headers with enough confidence, so the document was treated as a single block.")
        guardrail_status = str(contract.metadata.get("clause_guardrail_status", "")).strip()
        if guardrail_status == "rejected":
            warnings.append("The LLM reviewed the segmentation, but the deterministic version was kept.")
        elif guardrail_status == "accepted_low_confidence":
            warnings.append("The LLM improved the segmentation with low confidence. It is worth reviewing the clauses before continuing.")
        guardrail_warning = str(contract.metadata.get("clause_guardrail_warning", "")).strip()
        if guardrail_warning and guardrail_status != "accepted":
            warnings.append(guardrail_warning)

        return TrustSupportArtifact(
            contract_id=contract.contract_id,
            source_path=contract.source_path,
            generated_steps=[
                "semantic_transformation",
                "source_linking",
                "trust_support",
            ],
            warnings=warnings,
            provenance_summary=self.provenance_builder.build_summary(contract),
        )
