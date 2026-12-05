from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.workflows.schemas import AttemptView, RetryPolicy, RunView


class EventMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid")
    error_code: str | None = None
    retry_eligible: bool | None = None
    delay_seconds: float | None = None
    next_attempt_at: datetime | None = None
    reason: str | None = None


class ObservedEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1, 2]
    run_id: UUID
    sequence_number: int = Field(ge=1)
    event_type: str
    step_key: str | None = None
    attempt_number: int | None = None
    workflow_status: str
    step_status: str | None = None
    attempt_status: str | None = None
    duration_ms: int | None = None
    checkpoint_available: bool | None = None
    created_at: datetime
    description: str
    metadata: EventMetadata


class ObservedHistory(BaseModel):
    items: list[ObservedEvent]
    next_cursor: int
    has_more: bool
    watermark: int


class StepDefinitionView(BaseModel):
    step_key: str
    title: str
    purpose: str
    dependencies: list[str]


class ObservedStep(BaseModel):
    id: UUID
    step_key: str
    step_order: int
    status: str
    attempt_count: int
    cycle_attempt_count: int
    started_at: datetime | None
    completed_at: datetime | None
    duration_ms: int | None
    error_code: str | None
    error_message: str | None
    checkpoint_available: bool
    safe_inputs: dict[str, str | int | float | bool | None]
    safe_outputs: dict[str, str | int | float | bool | None]
    attempts: list[AttemptView]
    attempts_truncated: bool


class ExecutionTiming(BaseModel):
    wall_clock_ms: int
    active_attempt_ms: int
    interrupted_elapsed_ms: int = Field(ge=0)
    unmeasured_attempt_count: int = Field(ge=0)
    initial_queue_ms: int
    retry_wait_ms: int
    user_input_wait_ms: int
    slowest_step_key: str | None


class WorkflowSnapshot(BaseModel):
    schema_version: Literal[1] = 1
    run: RunView
    workflow_mode: str
    job_title: str | None
    company: str | None
    server_time: datetime
    last_event_sequence: int
    definition_supported: bool
    definition: list[StepDefinitionView]
    steps: list[ObservedStep]
    completed_steps: int
    total_steps: int
    retry_count: int
    current_step_key: str | None
    policy: RetryPolicy
    waiting_reason: str | None
    timing: ExecutionTiming
    can_retry: bool
    can_resume: bool
    can_cancel: bool
    results_available: bool


class AttemptItem(AttemptView):
    step_key: str


class AttemptPage(BaseModel):
    items: list[AttemptItem]
    total: int
    limit: int
    offset: int


class RunSummary(BaseModel):
    run_id: UUID
    workflow_type: str
    workflow_version: int
    workflow_mode: str
    job_title: str | None
    company: str | None
    status: str
    created_at: datetime
    completed_at: datetime | None
    duration_ms: int | None
    completed_steps: int
    total_steps: int
    retry_count: int


class SummaryPage(BaseModel):
    items: list[RunSummary]
    total: int
    limit: int
    offset: int
