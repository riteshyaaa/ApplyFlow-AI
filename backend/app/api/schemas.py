from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class HealthStatus(BaseModel):
    status: str


class ReadinessStatus(BaseModel):
    status: str
    database: str
    # Avoid shadowing BaseModel.schema.
    schema_state: str = Field(serialization_alias="schema")


class SafeError(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: SafeError


class SessionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    workspace_name: str
    theme: Literal["light", "dark", "system"]
    created_at: datetime
    expires_at: datetime
    csrf_token: str
    limitations: str = (
        "Anonymous browser session, not an account. Clearing cookies or session expiry "
        "removes access. Sessions expire after seven days by default; no cross-device recovery."
    )


class SessionPreferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workspace_name: str | None = Field(default=None, min_length=1, max_length=80)
    theme: Literal["light", "dark", "system"] | None = None

    @field_validator("workspace_name", "theme", mode="before")
    @classmethod
    def no_explicit_null(cls, value):
        if value is None:
            raise ValueError("Use a value or omit the field")
        return value

    @field_validator("workspace_name")
    @classmethod
    def clean_name(cls, value):
        if value is None:
            return value
        value = value.strip()
        if not value or any(ord(char) < 32 for char in value):
            raise ValueError("Workspace name must contain readable text")
        return value


class DeletionResult(BaseModel):
    deleted: bool


class FoundationService(BaseModel):
    name: str
    technology: str
    description: str


class Milestone(BaseModel):
    phase: int
    title: str
    status: Literal["documented", "available", "in_progress", "planned"]
    description: str


class WorkflowDefinition(BaseModel):
    key: str
    title: str
    description: str
    phase: int


class Foundation(BaseModel):
    product: str
    tagline: str
    phase: int
    phase_name: str
    workflow_enabled: bool
    provider_status: str
    services: list[FoundationService]
    milestones: list[Milestone]
    workflow_steps: list[WorkflowDefinition]
    limitations: list[str]
