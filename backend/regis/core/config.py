"""Typed configuration via Pydantic Settings (doc 03 §6, doc 28).

Profiles: development | staging | production
All secrets via ENV (never in files). Validation on startup.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, Field, PostgresDsn, RedisDsn, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseModel):
    """Database connection settings."""

    host: str = "localhost"
    port: int = 5432
    user: str = "regis"
    password: str = ""
    name: str = "regis"
    pool_size: int = 10
    max_overflow: int = 5
    pool_timeout: float = 30.0
    pool_recycle: int = 3600
    echo: bool = False
    sslmode: Literal["disable", "require", "verify-ca", "verify-full"] = "disable"

    @computed_field
    @property
    def url(self) -> PostgresDsn:
        return PostgresDsn.build(
            scheme="postgresql+asyncpg",
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            path=self.name,
            query={"sslmode": self.sslmode} if self.sslmode != "disable" else None,
        )

    @computed_field
    @property
    def sync_url(self) -> str:
        """Sync URL for Alembic migrations."""
        return PostgresDsn.build(
            scheme="postgresql",
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            path=self.name,
            query={"sslmode": self.sslmode} if self.sslmode != "disable" else None,
        ).__str__()


class RedisSettings(BaseModel):
    """Redis connection settings."""

    host: str = "localhost"
    port: int = 6379
    password: str | None = None
    db: int = 0
    max_connections: int = 50
    socket_timeout: float = 5.0
    socket_connect_timeout: float = 5.0
    decode_responses: bool = True

    @computed_field
    @property
    def url(self) -> RedisDsn:
        return RedisDsn.build(
            scheme="redis",
            username=None,
            password=self.password,
            host=self.host,
            port=self.port,
            path=f"/{self.db}",
        )


class ProviderConfigEntry(BaseModel):
    """Configuration for a single OpenAI-compatible provider."""

    id: str | None = None
    name: str
    base_url: str
    api_key: str
    timeout: float = 60.0
    max_retries: int = 3
    weight: int = 100
    enabled: bool = True
    headers: dict[str, str] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)


class ProviderSettings(BaseModel):
    """LLM provider settings."""

    # 9router
    ninerouter_enabled: bool = True
    ninerouter_base_url: str = "http://localhost:20128"
    ninerouter_api_key: str = ""
    ninerouter_timeout: float = 60.0
    ninerouter_max_retries: int = 3
    ninerouter_weight: int = 100

    # Additional OpenAI-compatible providers
    openai_compatible: list[ProviderConfigEntry] = Field(default_factory=list)

    # Legacy single provider (deprecated)
    base_url: str = "http://localhost:20128"
    api_key: str = ""
    default_model: str = "nvidia/nvidia/nemotron-3-ultra-550b-a55b"
    timeout: float = 60.0
    max_retries: int = 3
    stub_enabled: bool = True
    stub_responses: dict[str, str] = Field(default_factory=dict)


class RateLimitSettings(BaseModel):
    """Rate limiting settings."""

    enabled: bool = True
    # Default (anonymous/IP-based)
    anonymous_capacity: int = 20
    anonymous_refill_rate: float = 2.0  # 2 req/s
    # Authenticated users (JWT)
    user_capacity: int = 100
    user_refill_rate: float = 10.0  # 10 req/s
    # API key requests
    api_key_capacity: int = 1000
    api_key_refill_rate: float = 50.0  # 50 req/s
    # Default fallback
    default_capacity: int = 100
    default_refill_rate: float = 10.0


class SecuritySettings(BaseModel):
    """Security/auth settings."""

    secret_key: str = ""
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 30
    refresh_token_ttl_days: int = 7
    bcrypt_rounds: int = 12
    api_key_prefix: str = "regis_"
    api_key_hash_rounds: int = 12
    # Content Security Policy
    csp_policy: str = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https: wss:; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    # HSTS
    hsts_max_age: int = 31536000


class LoggingSettings(BaseModel):
    """Logging settings."""

    level: str = "INFO"
    pretty: bool = False
    redact_extra_patterns: str = ""


class CorsSettings(BaseModel):
    """CORS settings."""

    allow_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:5173", "http://localhost:8001"])
    allow_credentials: bool = True
    allow_methods: list[str] = Field(default_factory=lambda: ["*"])
    allow_headers: list[str] = Field(default_factory=lambda: ["*"])


class AppSettings(BaseSettings):
    """Main application settings. Loads all env vars with REGIS_ prefix."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_prefix="REGIS_",
    )

    # Profile: development | staging | production
    profile: Literal["development", "staging", "production"] = "development"

    # Core
    project_name: str = "REGIS"
    version: str = "0.1.0"
    api_prefix: str = "/api/v1"
    debug: bool = False

    # Database (REGIS_DB_*)
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "regis"
    db_password: str = ""
    db_name: str = "regis"
    db_pool_size: int = 10
    db_max_overflow: int = 5
    db_pool_timeout: float = 30.0
    db_pool_recycle: int = 3600
    db_echo: bool = False
    db_sslmode: Literal["disable", "require", "verify-ca", "verify-full"] = "disable"

    # Redis (REGIS_REDIS_*)
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str | None = None
    redis_db: int = 0
    redis_max_connections: int = 50
    redis_socket_timeout: float = 5.0
    redis_socket_connect_timeout: float = 5.0
    redis_decode_responses: bool = True

    # Provider (REGIS_PROVIDER_*)
    provider_base_url: str = "http://localhost:20128"
    provider_api_key: str = ""
    provider_default_model: str = "nvidia/nvidia/nemotron-3-ultra-550b-a55b"
    provider_timeout: float = 60.0
    provider_max_retries: int = 3
    provider_stub_enabled: bool = False

    # Rate Limit (REGIS_RATE_LIMIT_*)
    rate_limit_enabled: bool = True
    rate_limit_anonymous_capacity: int = 20
    rate_limit_anonymous_refill_rate: float = 2.0
    rate_limit_user_capacity: int = 100
    rate_limit_user_refill_rate: float = 10.0
    rate_limit_api_key_capacity: int = 1000
    rate_limit_api_key_refill_rate: float = 50.0
    rate_limit_default_capacity: int = 100
    rate_limit_default_refill_rate: float = 10.0

    # Security (REGIS_SECURITY_*)
    security_secret_key: str = ""
    security_jwt_algorithm: str = "HS256"
    security_access_token_ttl_minutes: int = 30
    security_refresh_token_ttl_days: int = 7
    security_bcrypt_rounds: int = 12
    security_api_key_prefix: str = "regis_"
    security_api_key_hash_rounds: int = 12

    # Logging (REGIS_LOG_*)
    log_level: str = "INFO"
    log_pretty: bool = False
    log_redact_extra_patterns: str = ""

    # CORS (REGIS_CORS_*)
    cors_allow_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:5173"])
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = Field(default_factory=lambda: ["*"])
    cors_allow_headers: list[str] = Field(default_factory=lambda: ["*"])

    @computed_field
    @property
    def is_dev(self) -> bool:
        return self.profile == "development"

    @computed_field
    @property
    def is_prod(self) -> bool:
        return self.profile == "production"

    @computed_field
    @property
    def database(self) -> DatabaseSettings:
        return DatabaseSettings(
            host=self.db_host,
            port=self.db_port,
            user=self.db_user,
            password=self.db_password,
            name=self.db_name,
            pool_size=self.db_pool_size,
            max_overflow=self.db_max_overflow,
            pool_timeout=self.db_pool_timeout,
            pool_recycle=self.db_pool_recycle,
            echo=self.db_echo,
            sslmode=self.db_sslmode,
        )

    @computed_field
    @property
    def redis(self) -> RedisSettings:
        return RedisSettings(
            host=self.redis_host,
            port=self.redis_port,
            password=self.redis_password,
            db=self.redis_db,
            max_connections=self.redis_max_connections,
            socket_timeout=self.redis_socket_timeout,
            socket_connect_timeout=self.redis_socket_connect_timeout,
            decode_responses=self.redis_decode_responses,
        )

    @computed_field
    @property
    def provider(self) -> ProviderSettings:
        return ProviderSettings(
            # 9router
            ninerouter_enabled=True,  # Always enable 9router if URL is set
            ninerouter_base_url=self.provider_base_url,
            ninerouter_api_key=self.provider_api_key,
            ninerouter_timeout=self.provider_timeout,
            ninerouter_max_retries=self.provider_max_retries,
            ninerouter_weight=100,
            # Legacy
            base_url=self.provider_base_url,
            api_key=self.provider_api_key,
            default_model=self.provider_default_model,
            timeout=self.provider_timeout,
            max_retries=self.provider_max_retries,
            stub_enabled=self.provider_stub_enabled,
        )

    @computed_field
    @property
    def rate_limit(self) -> RateLimitSettings:
        return RateLimitSettings(
            enabled=self.rate_limit_enabled,
            anonymous_capacity=self.rate_limit_anonymous_capacity,
            anonymous_refill_rate=self.rate_limit_anonymous_refill_rate,
            user_capacity=self.rate_limit_user_capacity,
            user_refill_rate=self.rate_limit_user_refill_rate,
            api_key_capacity=self.rate_limit_api_key_capacity,
            api_key_refill_rate=self.rate_limit_api_key_refill_rate,
            default_capacity=self.rate_limit_default_capacity,
            default_refill_rate=self.rate_limit_default_refill_rate,
        )

    @computed_field
    @property
    def security(self) -> SecuritySettings:
        return SecuritySettings(
            secret_key=self.security_secret_key,
            jwt_algorithm=self.security_jwt_algorithm,
            access_token_ttl_minutes=self.security_access_token_ttl_minutes,
            refresh_token_ttl_days=self.security_refresh_token_ttl_days,
            bcrypt_rounds=self.security_bcrypt_rounds,
            api_key_prefix=self.security_api_key_prefix,
            api_key_hash_rounds=self.security_api_key_hash_rounds,
        )

    @computed_field
    @property
    def logging(self) -> LoggingSettings:
        return LoggingSettings(
            level=self.log_level,
            pretty=self.log_pretty,
            redact_extra_patterns=self.log_redact_extra_patterns,
        )

    @computed_field
    @property
    def cors(self) -> CorsSettings:
        return CorsSettings(
            allow_origins=self.cors_allow_origins,
            allow_credentials=self.cors_allow_credentials,
            allow_methods=self.cors_allow_methods,
            allow_headers=self.cors_allow_headers,
        )

    def validate_secrets(self) -> list[str]:
        """Check required secrets are set. Returns list of missing keys."""
        missing = []
        if self.is_prod:
            if not self.security_secret_key:
                missing.append("REGIS_SECURITY_SECRET_KEY")
            if not self.db_password:
                missing.append("REGIS_DB_PASSWORD")
            if not self.provider_api_key:
                missing.append("REGIS_PROVIDER_API_KEY")
        return missing


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Cached settings instance. Call once at startup."""
    settings = AppSettings()
    missing = settings.validate_secrets()
    if missing:
        import warnings

        warnings.warn(f"Missing required secrets for profile '{settings.profile}': {missing}", stacklevel=2)
    return settings


# Convenience for tests to override
def reset_settings_cache() -> None:
    get_settings.cache_clear()