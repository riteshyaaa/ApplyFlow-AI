from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AnyHttpUrl, Field, model_validator

from backend.app.processing.schemas import StrictModel

ApplicationStatus = Literal[
    "SAVED",
    "PREPARING",
    "APPLIED",
    "INTERVIEWING",
    "OFFER",
    "REJECTED",
    "WITHDRAWN",
]
ApplicationSort = Literal[
    "created_desc",
    "created_asc",
    "updated_desc",
    "score_desc",
    "follow_up_asc",
    "applied_desc",
]
FollowUpFilter = Literal["all", "overdue", "today", "upcoming", "none"]
ExportSection = Literal[
    "overview",
    "requirements",
    "compatibility",
    "evidence",
    "recommendations",
    "limitations",
    "materials",
    "workflow",
]


class ApplicationCreate(StrictModel):
    idempotency_key: str = Field(
        min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )
    role_title: str = Field(min_length=1, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    employment_type: str | None = Field(default=None, max_length=24)
    job_url: AnyHttpUrl | None = None
    notes: str = Field(default="", max_length=5000)
    follow_up_date: date | None = None
    follow_up_note: str = Field(default="", max_length=3000)

    @model_validator(mode="after")
    def trim_required_title(self):
        if not self.role_title.strip():
            raise ValueError("Role title cannot be blank.")
        return self


class ApplicationFromRunCreate(StrictModel):
    idempotency_key: str = Field(
        min_length=8, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$"
    )
    role_title: str | None = Field(default=None, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    employment_type: str | None = Field(default=None, max_length=24)
    job_url: AnyHttpUrl | None = None
    notes: str = Field(default="", max_length=5000)
    follow_up_date: date | None = None
    follow_up_note: str = Field(default="", max_length=3000)


class ApplicationUpdate(StrictModel):
    expected_revision: int = Field(ge=1)
    role_title: str | None = Field(default=None, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    location: str | None = Field(default=None, max_length=160)
    employment_type: str | None = Field(default=None, max_length=24)
    job_url: AnyHttpUrl | None = None
    notes: str | None = Field(default=None, max_length=5000)
    follow_up_date: date | None = None
    follow_up_note: str | None = Field(default=None, max_length=3000)
    applied_date: date | None = None

    @model_validator(mode="after")
    def title_cannot_be_blank(self):
        if "role_title" in self.model_fields_set and self.role_title is not None:
            if not self.role_title.strip():
                raise ValueError("Role title cannot be blank.")
        return self


class ApplicationStatusUpdate(StrictModel):
    expected_revision: int = Field(ge=1)
    status: ApplicationStatus
    confirm_applied: bool = False
    applied_date: date | None = None


class ApplicationFollowUpUpdate(StrictModel):
    expected_revision: int = Field(ge=1)
    follow_up_date: date | None
    follow_up_note: str = Field(max_length=3000)


class ApplicationRevisionInput(StrictModel):
    expected_revision: int = Field(ge=1)


class ApplicationView(StrictModel):
    id: UUID
    source_run_id: UUID | None
    source_provider_mode: str
    role_title: str
    company: str | None
    location: str | None
    employment_type: str | None
    job_url: str | None
    status: ApplicationStatus
    applied_date: date | None
    follow_up_date: date | None
    follow_up_note: str
    notes: str
    compatibility_score: float | None
    revision: int
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ApplicationStatusHistoryView(StrictModel):
    id: UUID
    previous_status: ApplicationStatus | None
    new_status: ApplicationStatus
    changed_at: datetime


class ApplicationPage(StrictModel):
    items: list[ApplicationView]
    total: int
    limit: int
    offset: int
    has_more: bool


class StatusCount(StrictModel):
    status: ApplicationStatus
    count: int


class MonthlyCount(StrictModel):
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    count: int


class DashboardActivity(StrictModel):
    id: str
    activity_type: Literal["application_created", "status_changed", "analysis_completed", "analysis_failed"]
    title: str
    detail: str
    created_at: datetime
    application_id: UUID | None = None
    run_id: UUID | None = None


class FollowUpItem(StrictModel):
    application_id: UUID
    role_title: str
    company: str | None
    status: ApplicationStatus
    follow_up_date: date
    follow_up_note: str


class DashboardSummary(StrictModel):
    local_today: date
    opportunities_analyzed: int
    completed_analyses: int
    failed_analyses: int
    saved_opportunities: int
    submitted_applications: int
    active_interviews: int
    upcoming_follow_ups: int
    average_compatibility_score: float | None
    status_breakdown: list[StatusCount]
    monthly_opportunities: list[MonthlyCount]
    activity: list[DashboardActivity]
    follow_ups: list[FollowUpItem]


class MaterialEditInput(StrictModel):
    expected_revision: int = Field(ge=1)
    content: str = Field(min_length=1, max_length=6000)

    @model_validator(mode="after")
    def content_has_text(self):
        if not self.content.strip():
            raise ValueError("Material content cannot be blank.")
        return self


class MaterialResetInput(StrictModel):
    expected_revision: int = Field(ge=1)


class MaterialVersionView(StrictModel):
    id: UUID
    run_id: UUID
    material_type: str
    original_content: str
    content: str
    revision: int
    is_edited: bool
    updated_at: datetime | None
    version_count: int


class MaterialVersionPage(StrictModel):
    items: list[MaterialVersionView]


class ExportFile(StrictModel):
    filename: str
    content_type: Literal["text/markdown", "application/json", "text/csv; charset=utf-8"]
    content: str
    record_count: int | None = None


class AnalysisExportInput(StrictModel):
    format: Literal["markdown", "json"] = "markdown"
    sections: list[ExportSection] | None = Field(default=None, max_length=8)
