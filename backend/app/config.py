"""Settings, read from environment variables or a local .env file."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-secret-change-me-before-deploying"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://casecracker:casecracker@localhost:5432/casecracker"
    environment: str = "development"  # "production" turns on the strict checks
    jwt_secret: str = DEV_SECRET
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    login_max_failures: int = 5
    login_window_minutes: int = 15
    cors_origins: str = "http://localhost:5173"
    # The first administrator, created by `python -m app.seed` if none exists.
    admin_name: str = "Administrator"
    admin_email: str = ""
    admin_password: str = ""

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Hosts such as Render hand out postgres:// URLs; SQLAlchemy needs the driver name."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix):]
        return url

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.is_production and (settings.jwt_secret == DEV_SECRET or len(settings.jwt_secret) < 32):
        raise RuntimeError("Set JWT_SECRET to a random value of at least 32 characters in production.")
    return settings
