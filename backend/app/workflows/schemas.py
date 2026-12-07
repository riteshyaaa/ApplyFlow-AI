from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator
from backend.app.processing.schemas import AnalysisInput


class RetryPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_attempts: int = Field(default=3, ge=1, le=5)
    backoff_base_seconds: float = Field(default=0.5, ge=0.01, le=30)
    max_retry_delay_seconds: float = Field(default=30, ge=0.01, le=120)
    step_timeout_seconds: float = Field(default=10, ge=0.05, le=60)


def retry_policy_from_configuration(configuration: dict) -> RetryPolicy:
    values = {
        key: value
        for key, value in configuration.items()
        if not key.startswith("_") and key != "reliability_lab"
    }
    return RetryPolicy.model_validate(values)


class SyntheticInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: Literal["engine-sample-v1", "analyst-sample-v1", "designer-sample-v1"] = "engine-sample-v1"


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_type: Literal["deterministic_development"] = "deterministic_development"
    workflow_version: Literal[1] = 1
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    input_data: SyntheticInput = Field(default_factory=SyntheticInput)
    configuration: RetryPolicy = Field(default_factory=RetryPolicy)


class RunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    workflow_type: str
    workflow_version: int
    status: str
    adapter: str = "deterministic-development-v1 (not AI or resume processing)"
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    updated_at: datetime
    heartbeat_at: datetime | None
    next_attempt_at: datetime | None
    cancellation_requested: bool
    error_code: str | None
    error_message: str | None
    final_result: dict | None
    last_event_sequence: int

    @model_validator(mode="after")
    def actual_adapter(self):
        if self.workflow_type == "resume_analysis":
            self.adapter = "resume-analysis-v1 (provider mode recorded in results)"
        return self


class AnalysisRunInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_type: Literal["resume_analysis"]
    workflow_version: Literal[1] = 1
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    input_data: AnalysisInput
    configuration: RetryPolicy = Field(default_factory=lambda: RetryPolicy(step_timeout_seconds=60))


class RunPage(BaseModel):
    items: list[RunView]
    total: int
    limit: int
    offset: int


class AttemptView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    attempt_number: int
    status: str
    started_at: datetime
    completed_at: datetime | None
    duration_ms: int | None
    error_code: str | None
    error_message: str | None


class StepView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    step_key: str
    step_order: int
    status: str
    attempt_count: int
    cycle_attempt_count: int
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    input_summary: str | None
    output_summary: str | None
    checkpoint_data: dict | None
    error_code: str | None
    error_message: str | None
    attempts: list[AttemptView] = Field(default_factory=list)


class EventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    run_id: UUID
    step_id: UUID | None
    sequence_number: int
    event_type: str
    event_data: dict
    created_at: datetime


class EventPage(BaseModel):
    items: list[EventView]
    next_cursor: int
    has_more: bool


class TestInjection(BaseModel):
    """Trusted Python test interface ONLY. Never accepted by RunInput/REST."""
    model_config = ConfigDict(extra="forbid")
    scenario: Literal["timeout_once", "rate_limit_once", "permanent", "invalid_output", "step_timeout", "checkpoint_failure", "transient_always", "wait_for_input", "delay"]
    step_key: str = "generate_materials"
    delay_seconds: float = Field(default=0.5, ge=0, le=60)


class ExecutionContext(BaseModel):
    run_id: UUID
    step_id: UUID
    step_key: str
    step_order: int
    attempt_number: int
    cycle_attempt: int
    input_data: SyntheticInput | AnalysisInput
    workflow_type: str = "deterministic_development"
    workflow_version: int = 1
    worker_id: str = ""
    lease_generation: int = 0
    source_data: dict = Field(default_factory=dict)
    dependencies: dict[str, dict]
    policy: RetryPolicy
    injection: TestInjection | None = None
    reliability_scenario: str | None = None


class StepResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    adapter: Literal["deterministic-development-v1"]
    step_key: str
    marker: int
    dependency_markers: list[int]
