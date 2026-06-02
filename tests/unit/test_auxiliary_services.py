from koa.features.multiple_data_sources.schemas import RegisterSourceRequest
from koa.features.multiple_data_sources.source_registry import SourceRegistry
from koa.features.multiple_data_sources.service import MultipleDataSourcesService
from koa.features.user_information_needs.schemas import (
    ClarificationCommitmentCreateRequest,
    SessionCreateRequest,
)
from koa.features.user_information_needs.service import UserInformationNeedsService
from koa.features.user_information_needs.storage import InMemoryUserInformationNeedsStorage


def test_user_information_needs_service_creates_and_reads_session() -> None:
    service = UserInformationNeedsService(storage=InMemoryUserInformationNeedsStorage())

    created = service.create_session(
        SessionCreateRequest(
            provider="openai",
            api_key="secret",
            user_information_needs="Need a deterministic answer about service contracts.",
            case_name="BNDES test",
        )
    )
    read_back = service.get_session(created.session_id)

    assert read_back is not None
    assert read_back.session_id == created.session_id
    assert read_back.has_api_key is True


def test_user_information_needs_service_persists_clarification() -> None:
    service = UserInformationNeedsService(storage=InMemoryUserInformationNeedsStorage())
    created = service.create_session(
        SessionCreateRequest(
            provider="openai",
            user_information_needs="Need a deterministic answer.",
        )
    )

    updated = service.save_clarification_commitment(
        ClarificationCommitmentCreateRequest(
            session_id=created.session_id,
            category="policy",
            question="Which interpretation should be used?",
            selected_option="Use the stricter interpretation",
            source_stage="semantic_ground",
        )
    )

    assert len(updated.clarification_commitments) == 1
    assert updated.clarification_commitments[0].selected_option == "Use the stricter interpretation"


def test_multiple_data_sources_service_registers_source() -> None:
    registry = SourceRegistry()
    service = MultipleDataSourcesService(registry=registry)

    source = service.register_source(
        RegisterSourceRequest(name="Contracts", path="C:/tmp/contracts")
    )

    assert source.name == "Contracts"
    assert source.source_id
