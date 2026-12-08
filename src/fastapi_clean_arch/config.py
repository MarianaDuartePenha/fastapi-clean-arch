"""Configuração via ambiente (12-factor). Nenhum segredo real no código."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_PREFIXES = ("change-me", "dev-only", "troque", "example")


class Settings(BaseSettings):
    """Settings carregadas de ``LOJA01_*`` e, opcionalmente, de ``.env``."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="LOJA01_",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "loja_01 Orders API"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"

    database_url: str = "sqlite+pysqlite:///./loja01.db"

    jwt_secret: SecretStr = SecretStr("dev-only-change-me-0000000000000000000000000000")
    jwt_issuer: str = "https://auth.loja01.example"
    jwt_audience: str = "loja01-api"
    jwt_ttl_seconds: int = Field(default=900, ge=60, le=3600)

    bootstrap_admin_email: str | None = None
    bootstrap_admin_password: SecretStr | None = None

    rate_limit_capacity: int = Field(default=120, ge=1)
    rate_limit_refill_per_second: float = Field(default=2.0, gt=0)
    auth_rate_limit_capacity: int = Field(default=10, ge=1)
    auth_rate_limit_refill_per_second: float = Field(default=0.1, gt=0)

    allowed_hosts: list[str] = Field(default_factory=lambda: ["*"])

    @field_validator("jwt_secret")
    @classmethod
    def _validate_secret(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT secret precisa ter ao menos 32 caracteres")
        return value

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        if not value.startswith(("sqlite+", "postgresql+")):
            raise ValueError("database_url deve usar SQLite ou PostgreSQL")
        return value

    @model_validator(mode="after")
    def _validate_production(self) -> Settings:
        if (self.bootstrap_admin_email is None) != (self.bootstrap_admin_password is None):
            raise ValueError(
                "bootstrap_admin_email e bootstrap_admin_password devem ser informados juntos"
            )
        if self.environment == "production":
            if self.debug:
                raise ValueError("debug deve ser False em produção")
            secret = self.jwt_secret.get_secret_value().lower()
            if secret.startswith(_PLACEHOLDER_PREFIXES):
                raise ValueError("JWT secret de exemplo não pode ser usado em produção")
            if self.allowed_hosts == ["*"]:
                raise ValueError("allowed_hosts explícito é obrigatório em produção")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def docs_enabled(self) -> bool:
        return not self.is_production
