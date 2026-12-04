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
