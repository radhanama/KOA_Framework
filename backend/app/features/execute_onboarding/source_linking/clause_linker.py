from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.schemas import ClauseSourceLink, SourceLinksArtifact


class ClauseLinker:
    def build_links(self, contract: ContractModelArtifact) -> SourceLinksArtifact:
        return SourceLinksArtifact(
            contract_id=contract.contract_id,
            links=[
                ClauseSourceLink(
                    clause_id=clause.clause_id,
                    source_path=contract.source_path,
                    source_name=contract.source_name,
                    evidence_excerpt=clause.evidence_excerpt,
                )
                for clause in contract.clauses
            ],
        )
