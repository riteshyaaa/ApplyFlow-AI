from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from backend.app.workflows.schemas import RunView


ReliabilitySampleId = Literal["analyst-sample-v1", "designer-sample-v1"]
ReliabilityScenarioId = Literal[
    "timeout_retry",
    "rate_limit_retry",
    "manual_retry",
    "pause_resume",
    "cancel_running_step",
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReliabilitySample(StrictModel):
    id: ReliabilitySampleId
    title: str
    role_title: str
    company: str
    resume_excerpt: str
    job_brief: str
    disclaimer: str


class ReliabilityScenario(StrictModel):
    id: ReliabilityScenarioId
    title: str
    summary: str
    expected_path: str
    control_label: str
    simulated_failure: str


class ReliabilityCatalog(StrictModel):
    samples: list[ReliabilitySample]
    scenarios: list[ReliabilityScenario]
    data_notice: str
    execution_notice: str


class ReliabilityRunCreate(StrictModel):
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    sample_id: ReliabilitySampleId
    scenario_id: ReliabilityScenarioId


class ReliabilityRunSummary(StrictModel):
    run: RunView
    sample_id: ReliabilitySampleId
    scenario_id: ReliabilityScenarioId
    sample_title: str
    scenario_title: str


class ReliabilityRunPage(StrictModel):
    items: list[ReliabilityRunSummary]
    total: int
    limit: int
    offset: int


class ReliabilityRunCreateResult(StrictModel):
    id: UUID
    status: str
    created_at: datetime
