"""Configuración tipada centralizada de la aplicación."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _normalize_psycopg_dsn(value: str) -> str:
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value[len("postgres://") :]
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value[len("postgresql://") :]
    return value


class Settings(BaseSettings):
    """Parámetros de configuración cargados desde variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "ApoloDigital Gold Monitor"
    log_level: str = "INFO"

    database_url: str = Field(
        default="postgresql+psycopg://goldmonitor_app:dev_app_password@localhost:55432/goldmonitor"
    )
    database_migration_url: str = Field(
        default="postgresql+psycopg://goldmonitor_owner:dev_owner_password@localhost:55432/goldmonitor"
    )

    jwt_secret_key: str = Field(
        default="DEV_ONLY_UNSAFE_SECRET_CHANGE_IN_ENV_32CHARS",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    gold_quote_provider: Literal["goldapi_com", "goldapi_net"] = "goldapi_com"
    goldapi_com_base_url: str = "https://api.gold-api.com"
    goldapi_base_url: str = "https://app.goldapi.net"
    goldapi_api_key: str = ""
    goldapi_timeout_seconds: float = 10.0
    goldapi_monthly_quota_limit: int | None = None
    gold_circuit_breaker_threshold: int = 3
    gold_circuit_breaker_cooldown_seconds: int = 900

    bcb_base_url: str = "https://www.bcb.gob.bo"
    bcb_timeout_seconds: float = 15.0

    scheduler_enabled: bool = False
    poll_interval_minutes: int = 15
    stale_threshold_seconds: int = 1800

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])

    @field_validator("database_url", "database_migration_url", mode="before")
    @classmethod
    def _ensure_psycopg_driver(cls, v: object) -> object:
        if isinstance(v, str):
            return _normalize_psycopg_dsn(v)
        return v


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve una instancia cacheada de configuración."""
    return Settings()
