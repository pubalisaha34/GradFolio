"""Application settings.

All configuration is read from environment variables (or a local `.env` file),
so the same code runs on a laptop, in Docker and on a server. See `.env.example`
for the full list of variables.
"""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# The JWT secret used when none is set. Fine on a laptop, refused in production.
DEV_JWT_SECRET = "dev-only-secret-change-me-in-production-0000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # --- General -----------------------------------------------------------
    app_name: str = "GradFolio API"
    # Every route is served under this prefix, e.g. /api/auth/login.
    api_prefix: str = "/api"
    # "development" (default) or "production". In production the API refuses to start
    # with the built-in development JWT secret (see check_production_settings below).
    environment: str = "development"

    # --- Database ----------------------------------------------------------
    # SQLAlchemy URL. The default matches docker-compose.yml.
    # Hosted databases (Neon, Render, Supabase...) hand out URLs that start with
    # "postgres://" or "postgresql://"; they are rewritten to use the psycopg driver.
    database_url: str = "postgresql+psycopg://gradfolio:gradfolio@localhost:5432/gradfolio"

    # --- Security ----------------------------------------------------------
    # Secret used to sign JWTs. MUST be changed outside local development.
    jwt_secret_key: str = DEV_JWT_SECRET
    jwt_algorithm: str = "HS256"
    # How long a login token stays valid.
    access_token_expire_minutes: int = 60

    # --- CORS --------------------------------------------------------------
    # Comma-separated list of frontend origins allowed to call the API.
    cors_origins: str = "http://localhost:3000"

    # --- Resume uploads (module 3) -----------------------------------------
    # Where uploaded PDFs are kept: "local" (a folder on disk), "minio"
    # (an S3-compatible object store, used by docker-compose.yml) or "database"
    # (a table in PostgreSQL; used for online hosting, where the disk is wiped on restart).
    storage_backend: str = "local"
    # Folder used when storage_backend is "local".
    local_storage_dir: str = "storage"
    # Connection details used when storage_backend is "minio".
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "gradfolio"
    minio_secret_key: str = "gradfolio-secret"
    minio_bucket: str = "resumes"
    minio_secure: bool = False  # True when the store is served over HTTPS
    # Upload limits checked before a resume is parsed.
    max_resume_size_mb: int = 5
    max_resume_pages: int = 4
    # JSON file with the weights of the quality and ATS checks. Empty means the
    # default file that ships with the code (app/resume/scoring_weights.json).
    scoring_weights_path: str = ""

    # --- Domain readiness (module 5) ---------------------------------------
    # JSON file with the nine domain competency frameworks. Empty means the
    # default file that ships with the code (app/domains/frameworks.json).
    domain_frameworks_path: str = ""

    # --- Job matching (module 7, app/matching) ------------------------------
    # JSON file with the weights of the Job Match Score. Empty means the default
    # file that ships with the code (app/matching/match_weights.json).
    match_weights_path: str = ""
    # How text is compared by meaning:
    #   "auto"        use the Sentence Transformers model if it can be loaded, else the fallback
    #   "transformer" same as auto (the fallback still takes over if loading fails)
    #   "lexical"     never load the model; use the built-in word-overlap fallback
    semantic_backend: str = "auto"
    # Sentence Transformers model name (downloaded once, about 90 MB, then cached).
    semantic_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, url: str) -> str:
        """Accept the URL exactly as a hosting service shows it (postgres://... or postgresql://...)."""
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg://" + url[len(prefix) :]
        return url

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    def check_production_settings(self) -> None:
        """Stop the API from starting online with settings that are only safe on a laptop."""
        if not self.is_production:
            return
        if self.jwt_secret_key == DEV_JWT_SECRET or len(self.jwt_secret_key) < 32:
            raise RuntimeError(
                "ENVIRONMENT=production needs JWT_SECRET_KEY set to a long random value (32+ characters). "
                'Make one with: python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return the settings object (created once and then cached)."""
    return Settings()
