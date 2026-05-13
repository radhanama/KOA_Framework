from dataclasses import dataclass, field
import os


@dataclass(slots=True)
class Settings:
    app_name: str = "Eric Leao v3 BNDES Framework"
    app_version: str = "0.1.0"
    cors_origins: list[str] = field(default_factory=lambda: ["*"])


def get_settings() -> Settings:
    raw_origins = os.getenv("CORS_ORIGINS", "*").strip()
    origins = [item.strip() for item in raw_origins.split(",") if item.strip()] or ["*"]
    return Settings(
        app_name=os.getenv("APP_NAME", "Eric Leao v3 BNDES Framework").strip() or "Eric Leao v3 BNDES Framework",
        app_version=os.getenv("APP_VERSION", "0.1.0").strip() or "0.1.0",
        cors_origins=origins,
    )
