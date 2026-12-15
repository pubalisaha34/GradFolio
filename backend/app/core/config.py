"""Application settings.

All configuration is read from environment variables (or a local `.env` file),
so the same code runs on a laptop, in Docker and on a server. See `.env.example`
for the full list of variables.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- General -----------------------------------------------------------
    app_name: str = "GradFolio API"
    # Every route is served under this prefix, e.g. /api/auth/login.
    api_prefix: str = "/api"

    # --- Database ----------------------------------------------------------
    # SQLAlchemy URL. The default matches docker-compose.yml.
    database_url: str = "postgresql+psycopg://gradfolio:gradfolio@localhost:5432/gradfolio"

    # --- Security ----------------------------------------------------------
    # Secret used to sign JWTs. MUST be changed outside local development.
    jwt_secret_key: str = "dev-only-secret-change-me-in-production-0000"
    jwt_algorithm: str = "HS256"
    # How long a login token stays valid.
    access_token_expire_minutes: int = 60

    # --- CORS --------------------------------------------------------------
    # Comma-separated list of frontend origins allowed to call the API.
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the settings object (created once and then cached)."""
    return Settings()
