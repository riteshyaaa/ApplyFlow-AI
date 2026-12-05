from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    database_url: SecretStr
    app_environment: Literal["development", "test", "production"] = "development"
    port: int = Field(default=8080, ge=1, le=65535)
    cookie_secure: bool = True
    session_days: int = Field(default=7, ge=1, le=30)
    max_request_bytes: int = Field(default=32_768, ge=1024, le=1_048_576)
    session_creation_limit: int = Field(default=15, ge=1, le=100)
    workflow_queue: str = Field(default="default", min_length=1, max_length=80)
    worker_poll_seconds: float = Field(default=0.25, ge=0.01, le=30)
    worker_lease_seconds: float = Field(default=15, ge=0.3, le=300)
    worker_heartbeat_seconds: float = Field(default=2, ge=0.02, le=60)
    workflow_test_controls: bool = False
    workflow_run_limit: int = Field(default=100, ge=1, le=1000)
    workflow_creation_per_minute: int = Field(default=20, ge=1, le=100)
    sse_poll_seconds: float = Field(default=1, ge=0.02, le=10)
    sse_heartbeat_seconds: float = Field(default=10, ge=0.05, le=30)
    sse_batch_size: int = Field(default=100, ge=1, le=200)
    sse_session_limit: int = Field(default=3, ge=1, le=5)
    sse_global_limit: int = Field(default=20, ge=1, le=100)
    sse_max_age_seconds: float = Field(default=300, ge=0.1, le=900)
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=5 * 1024 * 1024)
    max_resume_pages: int = Field(default=30, ge=1, le=60)
    max_resume_characters: int = Field(default=50000, ge=100, le=50000)
    max_job_characters: int = Field(default=40000, ge=100, le=40000)
    max_screening_questions: int = Field(default=10, ge=0, le=10)
    max_concurrent_analyses: int = Field(default=2, ge=1, le=5)
    max_ai_calls_per_run: int = Field(default=6, ge=1, le=12)
    max_material_characters: int = Field(default=6000, ge=100, le=6000)
    ai_request_timeout_seconds: float = Field(default=35, ge=1, le=50)
    ai_model: str = Field(default="gpt-5.4-mini", max_length=80, pattern=r"^[A-Za-z0-9_.:-]+$")
    ai_integrations_openai_base_url: SecretStr | None = None
    ai_integrations_openai_api_key: SecretStr | None = None
    job_connect_timeout_seconds: float = Field(default=3, ge=0.1, le=10)
    job_read_timeout_seconds: float = Field(default=8, ge=0.1, le=15)
    job_max_response_bytes: int = Field(default=1048576, ge=1024, le=2097152)
    job_max_redirects: int = Field(default=3, ge=0, le=5)

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
            if url.get_backend_name() not in ("postgres", "postgresql"):
                raise ValueError
        except Exception:
            raise ValueError("DATABASE_URL must be a valid PostgreSQL URL") from None
        return value

    @property
    def cookie_name(self) -> str:
        return "__Host-applyflow" if self.cookie_secure else "applyflow-local"

    @property
    def sqlalchemy_url(self):
        url = make_url(self.database_url.get_secret_value())
        return url.set(drivername="postgresql+psycopg")


@lru_cache
def get_settings() -> Settings:
    return Settings()
