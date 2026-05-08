from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.clause_linker import ClauseLinker
from app.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact


class EvidenceLinker:
    def __init__(self) -> None:
        self.clause_linker = ClauseLinker()

    def link(self, contract: ContractModelArtifact) -> SourceLinksArtifact:
        return self.clause_linker.build_links(contract)
