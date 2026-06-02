from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.evidence_linker import EvidenceLinker
from app.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact


class SourceLinkingService:
    def __init__(self) -> None:
        self.evidence_linker = EvidenceLinker()

    def build_links(self, contract: ContractModelArtifact) -> SourceLinksArtifact:
        return self.evidence_linker.link(contract)
