"""Application configuration using Pydantic Settings v2"""

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import __version__


def crm_field_keys(value: list[str] | str) -> list[str]:
    """Canonical CRM allowlist shared by payload construction and delivery receipts."""
    keys = (value.split(",") if value.strip() else []) if isinstance(value, str) else value
    normalized = sorted({item.strip() for item in keys})
    if any(not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", key) for key in normalized):
        raise ValueError("FORM_CRM_FIELDS must list exact form field keys")
    return normalized


class Settings(BaseSettings):
    """Application settings with Pydantic v2"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Environment
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False

    # API
    api_host: str = "0.0.0.0"
    api_port: int = 8020
    api_workers: int = 4
    api_reload: bool = False
    api_title: str = "MDHAPS API"
    api_version: str = __version__
    api_description: str = "MDHAPS CMS - Headless + Analytics + Plugins + Search"

    # CORS
    # List settings accept JSON or comma-separated values in the environment
    # ("list[str] | str" lets pydantic-settings fall back when it isn't JSON)
    cors_origins: list[str] | str = Field(
        default_factory=lambda: [
            f"http://{host}:{port}"
            for host in ("localhost", "127.0.0.1")
            for port in (3010, 3011, 3012)
        ]
    )
    cors_credentials: bool = True
    # Explicit lists: the production check below rejects "*"
    cors_methods: list[str] | str = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    )
    cors_headers: list[str] | str = Field(
        default_factory=lambda: ["Authorization", "Content-Type", "X-MDHAPS-Session"]
    )
    # Trusted browser consoles. Empty means same origin (+ local dev ports).
    admin_origins: list[str] | str = Field(default_factory=list)
    # Additional same-site frontends permitted to read/write display preferences only.
    appearance_origins: list[str] | str = Field(default_factory=list)

    # Trusted Hosts
    allowed_hosts: list[str] | str = Field(default_factory=lambda: ["*"])

    # Security
    secret_key: str = Field(min_length=32)
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://mdhaps:password@localhost:5432/mdhaps"
    )

    # Per API process, PostgreSQL only. Leave capacity for maintenance and workers.
    db_pool_size: int = Field(default=10, ge=1)
    db_pool_max_overflow: int = Field(default=20, ge=0)
    db_pool_timeout_seconds: float = Field(default=30, gt=0)

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0")

    # Meilisearch
    search_enabled: bool = True  # Existing installations still reconnect after an outage.
    meilisearch_url: str = Field(default="http://localhost:7700")
    meilisearch_master_key: str | None = Field(default=None)
    meilisearch_reindex_timeout_seconds: int = Field(default=300, ge=1, le=3600)

    # Semantic (hybrid) search through Meilisearch embedders: off by default,
    # Ollama is local by default. Remote providers require an explicit URL.
    # All URLs here are resolved from Meilisearch.
    search_semantic_enabled: bool = False
    search_semantic_provider: Literal["ollama", "openai"] = "ollama"
    search_semantic_ollama_url: str = Field(default="http://host.docker.internal:11434")
    search_semantic_openai_base_url: str = ""
    search_semantic_openai_api_key: SecretStr | None = Field(default=None, repr=False)
    search_semantic_model: str = Field(default="bge-m3", min_length=1)
    search_semantic_embedder: str = Field(default="default", min_length=1)
    search_semantic_dimensions: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_embedding_endpoint(self) -> "Settings":
        if self.search_semantic_enabled:
            endpoint = (
                self.search_semantic_ollama_url if self.search_semantic_provider == "ollama"
                else self.search_semantic_openai_base_url
            )
            parsed = urlsplit(endpoint)
            if (
                parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment
            ):
                raise ValueError("Semantic search requires a provider base URL without credentials")
        return self

    # Visitor analytics in ClickHouse (HTTP interface); empty host = analytics is off
    clickhouse_host: str = Field(default="")
    clickhouse_port: int = Field(default=8123)
    clickhouse_user: str = Field(default="default")
    clickhouse_password: str = Field(default="")
    clickhouse_database: str = Field(default="mdhaps_analytics")
    clickhouse_secure: bool = False
    analytics_retention_days: int = Field(default=365, ge=1)
    analytics_flush_seconds: float = Field(default=5.0, gt=0)

    # OpenTelemetry tracing: on when an OTLP/HTTP endpoint is set
    # (e.g. http://127.0.0.1:4318 for a local collector or Jaeger)
    otel_exporter_otlp_endpoint: str | None = Field(default=None)
    otel_exporter_otlp_headers: str | None = Field(default=None)  # "key=value,key2=value2"
    otel_service_name: str = Field(default="mdhaps-api")
    otel_traces_sampler_ratio: float = Field(default=1.0, ge=0, le=1)

    # Only the agency console owns a registry. Managed installations leave this unset.
    fleet_dir: Path | None = None

    @field_validator("fleet_dir", mode="before")
    @classmethod
    def fleet_path(cls, value):
        if value is None or value == "":
            return None
        path = Path(value)
        if not path.is_absolute() or path.parent == path:
            raise ValueError("FLEET_DIR must be a dedicated absolute directory")
        return path.resolve()

    @model_validator(mode="after")
    def private_fleet_storage(self) -> "Settings":
        if self.fleet_dir and self.fleet_dir.is_relative_to(self.uploads_dir.resolve()):
            raise ValueError("FLEET_DIR must be outside public uploads")
        return self

    # Runtime JSON config: content types, site settings (defaults to <repo root>/config)
    config_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[3] / "config"
    )

    # Media storage (defaults to <repo root>/content/uploads)
    uploads_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[3] / "content" / "uploads"
    )

    # Backups made by scripts/backup.py (defaults to <repo root>/backups)
    backups_dir: Path = Field(
        default_factory=lambda: Path(__file__).resolve().parents[3] / "backups"
    )

    # Theme cache revalidation (PUT batches of tags, POST for legacy/single operations).
    theme_revalidate_url: str | None = Field(default=None)
    revalidate_secret: str | None = Field(default=None)
    # Defaults to the endpoint beside /api/revalidate. Standalone API can omit both.
    theme_runtime_url: str | None = Field(default=None)

    # Database lease renewed at one third of this interval by each active writer.
    sync_lease_seconds: int = Field(default=120, ge=3)
    sync_external_worker: bool = False

    # Scheduled publishing worker (one transaction per candidate).
    scheduler_interval_seconds: float = Field(default=60.0, gt=0)

    # Plugin host (core/plugin-host); unset = plugins are off
    plugin_host_url: str | None = Field(default=None)
    plugin_host_secret: str | None = Field(default=None)
    # One call to the host for a hook chain; hooks run inside a content transaction and stay short
    plugin_host_timeout: float = Field(default=15.0, gt=0)
    # Plugin routes (/api/ext/...) can be long-running (e.g. an LLM translation), they are not in a transaction
    plugin_route_timeout: float = Field(default=120.0, gt=0)

    # Request rate limit for /api/* per client IP (see app/security/rate_limit.py)
    rate_limit_enabled: bool = True
    rate_limit_requests: int = Field(default=300, ge=1)
    rate_limit_window_seconds: int = Field(default=60, ge=1)
    rate_limit_exempt_ips: list[str] | str = Field(default_factory=lambda: ["127.0.0.1", "::1"])

    # Webhooks to private/loopback addresses: None = allowed only in development
    webhooks_allow_private_networks: bool | None = Field(default=None)

    # Lead destinations are configured only on the server. A form stores channel names.
    form_admin_url: str = ""
    form_smtp_host: str = ""
    form_smtp_port: int = Field(default=587, ge=1, le=65535)
    form_smtp_security: Literal["starttls", "ssl"] = "starttls"
    form_smtp_username: str = Field(default="", repr=False)
    form_smtp_password: SecretStr | None = Field(default=None, repr=False)
    form_email_from: str = Field(default="", repr=False)
    form_email_to: str = Field(default="", repr=False)
    form_telegram_bot_token: SecretStr | None = Field(default=None, repr=False)
    form_telegram_chat_id: str = Field(default="", repr=False)
    form_crm_url: SecretStr | None = Field(default=None, repr=False)
    form_crm_token: SecretStr | None = Field(default=None, repr=False)
    form_crm_event_version: Literal["v1", "v2"] = "v1"
    form_crm_fields: list[str] | str = Field(default_factory=list)
    form_crm_idempotent: bool = False

    # MaxMind .mmdb database for /api/geo/locale (optional, needs the
    # maxminddb or geoip2 package); unset = the IP step is skipped and the
    # locale comes from the Accept-Language header
    geoip_db_path: str | None = Field(default=None)

    # Logging
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("form_crm_fields")
    @classmethod
    def crm_fields(cls, value: list[str] | str) -> list[str]:
        return crm_field_keys(value)

    @field_validator(
        "cors_origins", "cors_methods", "cors_headers", "admin_origins", "appearance_origins",
        "allowed_hosts", "rate_limit_exempt_ips",
        mode="before",
    )
    @classmethod
    def parse_comma_separated(cls, v: str | list[str]) -> list[str]:
        """Split "a,b,c" into a list"""
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @field_validator("admin_origins", "appearance_origins", mode="after")
    @classmethod
    def validate_browser_origins(cls, v: list[str], info) -> list[str]:
        schemes = {"https", "http"} if info.data.get("environment") == "development" else {"https"}
        for origin in v:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in schemes or not parsed.hostname or "*" in origin or "@" in origin
                or origin != f"{parsed.scheme}://{parsed.netloc}"
            ):
                raise ValueError(
                    f"{info.field_name.upper()} requires exact HTTPS origins (HTTP also allowed in development)"
                )
        return v

    @field_validator("cors_origins", "cors_methods", "cors_headers", mode="after")
    @classmethod
    def validate_cors_in_production(cls, v: list[str], info) -> list[str]:
        """Disallow wildcard CORS in production"""
        if info.data.get("environment") == "production" and "*" in v:
            raise ValueError(f"Wildcard '*' is not allowed in {info.field_name} in production")
        return v

    @field_validator("secret_key", "jwt_secret_key", mode="after")
    @classmethod
    def reject_placeholder_secrets_in_production(cls, v: str, info) -> str:
        """The .env.example values are long enough to pass min_length, so check them explicitly"""
        placeholder_markers = ("change", "your-", "secret-key-here", "example", "test-")
        if info.data.get("environment") == "production" and any(
            marker in v.lower() for marker in placeholder_markers
        ):
            raise ValueError(
                f"{info.field_name} looks like a placeholder; generate one, e.g. "
                "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )
        return v

    @property
    def is_production(self) -> bool:
        """Check if running in production"""
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development"""
        return self.environment == "development"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()
