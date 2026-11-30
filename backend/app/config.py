from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_JWT_SECRET = "dev-only-change-me-32-bytes-minimum-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    demo_mode: bool = False
    database_url: str = "sqlite:///./prooftrace.db"
    jwt_secret: str = DEFAULT_JWT_SECRET
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    storage_dir: str = "./storage"
    cors_origins: list[str] = ["http://localhost:3000"]
    public_origins: list[str] = ["http://localhost:3000"]
    llm_api_key: str | None = None
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 60
    job_worker_enabled: bool = True
    job_poll_interval_seconds: float = 0.25
    job_max_retries: int = 3
    job_lease_seconds: int = 120
    job_backoff_base_seconds: float = 1.0
    upload_max_bytes: int = 50 * 1024 * 1024
    upload_expiry_minutes: int = 30
    demo_reset_token: str = "dev-reset-token"
    demo_reset_interval_seconds: int = 24 * 60 * 60
    rate_limit_requests: int = 30
    rate_limit_window_seconds: int = 60

    @model_validator(mode="after")
    def validate_production_secret(self):
        if self.environment.lower() in {"production", "prod"}:
            if not self.jwt_secret or self.jwt_secret == DEFAULT_JWT_SECRET or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be a non-default secret of at least 32 characters in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
