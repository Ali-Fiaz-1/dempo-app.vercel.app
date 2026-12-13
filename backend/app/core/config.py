"""Application settings, read from environment variables or a .env file."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DEMPO API"
    environment: str = "local"  # local | staging | production
    api_prefix: str = "/api/v1"

    # Security. Override SECRET_KEY and ENCRYPTION_KEY outside local development.
    secret_key: str = "local-dev-only-secret-key-change-me-0123456789abcdef"
    encryption_key: str | None = None  # Fernet key for CNIC; derived from SECRET_KEY if empty
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15  # AUTH-02
    refresh_token_days: int = 7  # AUTH-02
    refresh_token_remember_days: int = 30  # AUTH-02 "Remember me"
    login_max_attempts: int = 5  # AUTH-03
    login_lock_minutes: int = 15  # AUTH-03

    # Storage
    database_url: str = "sqlite:///./dempo.db"
    redis_url: str = "redis://localhost:6379/0"

    # CORS: comma-separated origins; localhost on any port is always allowed in local env.
    cors_origins: str = ""

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        # Neon and Render give "postgres://" or "postgresql://" URLs; SQLAlchemy needs the psycopg driver name.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# The demo accounts use the reserved ".test" domain. The email validator rejects reserved
# domains, so allow ".test" everywhere except production.
if settings.environment != "production":
    import email_validator

    if "test" in email_validator.SPECIAL_USE_DOMAIN_NAMES:
        email_validator.SPECIAL_USE_DOMAIN_NAMES.remove("test")
