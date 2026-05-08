from project.api.adapters import configure_adapter_registry, get_adapter_registry
from app.core.config import get_settings


class DummyService:
    pass


def test_configure_adapter_registry_updates_service_slots() -> None:
    dummy = DummyService()
    registry = configure_adapter_registry(execute_onboarding_service=dummy)

    assert registry is get_adapter_registry()
    assert registry.execute_onboarding_service is dummy


def test_settings_expose_v2_runtime_configuration() -> None:
    settings = get_settings()

    assert settings.app_name
    assert settings.app_version
    assert settings.cors_origins
    assert not hasattr(settings, "legacy_api_base_url")
