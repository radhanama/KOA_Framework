from app.features.execute_onboarding.semantic_transformation.schemas import ContractModelArtifact
from app.features.execute_onboarding.source_linking.schemas import SourceLinksArtifact
from app.features.execute_onboarding.trust_support.schemas import TrustSupportArtifact
from app.features.execute_onboarding.trust_support.trace_builder import TraceBuilder


class TrustSupportService:
    def __init__(self) -> None:
        self.trace_builder = TraceBuilder()

    def build_report(
        self,
        contract: ContractModelArtifact,
        source_links: SourceLinksArtifact,
    ) -> TrustSupportArtifact:
        return self.trace_builder.build(contract, source_links)
