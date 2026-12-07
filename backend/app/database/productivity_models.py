import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.models import Base, utcnow

APPLICATION_STATUSES = (
    "SAVED",
    "PREPARING",
    "APPLIED",
    "INTERVIEWING",
    "OFFER",
    "REJECTED",
    "WITHDRAWN",
)

APPLICATION_STATUS_SQL = ",".join(f"'{status}'" for status in APPLICATION_STATUSES)


class ApplicationRecord(Base):
    __tablename__ = "af_applications"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({APPLICATION_STATUS_SQL})",
            name="ck_af_application_status",
        ),
        CheckConstraint(
            "source_provider_mode IN ('manual', 'openai', 'deterministic_test')",
            name="ck_af_application_source_provider",
        ),
        CheckConstraint("revision >= 1", name="ck_af_application_revision"),
        CheckConstraint(
            "compatibility_score IS NULL OR compatibility_score BETWEEN 0 AND 100",
            name="ck_af_application_score",
        ),
        UniqueConstraint("owner_id", "idempotency_key", name="uq_af_application_owner_key"),
        UniqueConstraint("owner_id", "source_run_id", name="uq_af_application_owner_run"),
        Index(
            "uq_af_application_owner_active_url",
            "owner_id",
            "normalized_job_url",
            unique=True,
            postgresql_where=text("normalized_job_url IS NOT NULL AND archived_at IS NULL"),
        ),
        Index(
            "ix_af_application_owner_archive_status_updated",
            "owner_id",
            "archived_at",
            "status",
            "updated_at",
        ),
        Index("ix_af_application_owner_follow_up", "owner_id", "follow_up_date"),
        Index("ix_af_application_owner_applied_date", "owner_id", "applied_date"),
        Index("ix_af_application_owner_score", "owner_id", "compatibility_score"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("af_sessions.id", ondelete="CASCADE"), nullable=False
    )
    source_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("af_workflow_runs.id", ondelete="SET NULL")
    )
    source_provider_mode: Mapped[str] = mapped_column(
        String(32), default="manual", nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    idempotency_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    company: Mapped[str | None] = mapped_column(String(160))
    role_title: Mapped[str] = mapped_column(String(160), nullable=False)
    location: Mapped[str | None] = mapped_column(String(160))
    employment_type: Mapped[str | None] = mapped_column(String(24))
    job_url: Mapped[str | None] = mapped_column(String(2000))
    normalized_job_url: Mapped[str | None] = mapped_column(String(2000))
    status: Mapped[str] = mapped_column(String(20), default="SAVED", nullable=False)
    applied_date: Mapped[date | None] = mapped_column(Date)
    follow_up_date: Mapped[date | None] = mapped_column(Date)
    follow_up_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    compatibility_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class ApplicationStatusHistory(Base):
    __tablename__ = "af_application_status_history"
    __table_args__ = (
        CheckConstraint(
            f"previous_status IS NULL OR previous_status IN ({APPLICATION_STATUS_SQL})",
            name="ck_af_application_history_previous",
        ),
        CheckConstraint(
            f"new_status IN ({APPLICATION_STATUS_SQL})",
            name="ck_af_application_history_new",
        ),
        Index("ix_af_application_history_app_changed", "application_id", "changed_at"),
        Index("ix_af_application_history_owner_changed", "owner_id", "changed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("af_applications.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("af_sessions.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class GeneratedMaterialVersion(Base):
    """Append-only user edits; revision 1 remains the original generated material."""

    __tablename__ = "af_material_versions"
    __table_args__ = (
        UniqueConstraint(
            "generated_material_id", "revision", name="uq_af_material_version_revision"
        ),
        CheckConstraint("revision > 1", name="ck_af_material_version_revision"),
        Index(
            "ix_af_material_version_owner_material",
            "owner_id",
            "generated_material_id",
            "revision",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    generated_material_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("af_generated_materials.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("af_sessions.id", ondelete="CASCADE"), nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_reset: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
