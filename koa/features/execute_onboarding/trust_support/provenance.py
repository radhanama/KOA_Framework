from koa.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact


class ProvenanceBuilder:
    def build_summary(self, contract: ContractModelArtifact) -> str:
        return (
            f"Contract {contract.contract_id} was generated from {contract.source_name} "
            f"with {len(contract.clauses)} clause sections."
        )
