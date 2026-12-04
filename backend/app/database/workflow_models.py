import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.models import Base, utcnow

RUN_STATES = "'QUEUED','RUNNING','RETRYING','WAITING_FOR_INPUT','COMPLETED','FAILED','CANCELED','INTERRUPTED'"
STEP_STATES = "'PENDING','RUNNING','SUCCEEDED','RETRYING','FAILED','SKIPPED','CANCELED'"


class WorkflowRun(Base):
    __tablename__ = "af_workflow_runs"
    __table_args__ = (
        UniqueConstraint("owner_id", "idempotency_key", name="uq_af_run_owner_key"),
        CheckConstraint(f"status IN ({RUN_STATES})", name="ck_af_run_status"),
        CheckConstraint("lease_generation >= 0 AND last_event_sequence >= 0", name="ck_af_run_counters"),
        Index("ix_af_queue_claim", "queue_name", "status", "next_attempt_at", "created_at"),
        Index("ix_af_run_owner_created", "owner_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_sessions.id", ondelete="CASCADE"), nullable=False)
    workflow_type: Mapped[str] = mapped_column(String(48), nullable=False)
    workflow_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    queue_name: Mapped[str] = mapped_column(String(80), nullable=False, default="default")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="QUEUED")
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    request_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    input_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    configuration: Mapped[dict] = mapped_column(JSONB, nullable=False)
    final_result: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    lease_owner: Mapped[str | None] = mapped_column(String(128))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    lease_generation: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancellation_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)
    last_event_sequence: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)


class WorkflowStep(Base):
    __tablename__ = "af_workflow_steps"
    __table_args__ = (
        UniqueConstraint("run_id", "step_key", name="uq_af_step_key"),
        UniqueConstraint("run_id", "step_order", name="uq_af_step_order"),
        CheckConstraint(f"status IN ({STEP_STATES})", name="ck_af_step_status"),
        CheckConstraint("attempt_count >= 0 AND cycle_attempt_count >= 0 AND step_order >= 0", name="ck_af_step_counters"),
        CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="ck_af_step_duration"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    step_key: Mapped[str] = mapped_column(String(64), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cycle_attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    input_summary: Mapped[str | None] = mapped_column(Text)
    output_summary: Mapped[str | None] = mapped_column(Text)
    checkpoint_data: Mapped[dict | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)


class StepAttempt(Base):
    __tablename__ = "af_step_attempts"
    __table_args__ = (
        UniqueConstraint("step_id", "attempt_number", name="uq_af_attempt_number"),
        CheckConstraint("status IN ('RUNNING','SUCCEEDED','FAILED','CANCELED','INTERRUPTED')", name="ck_af_attempt_status"),
        CheckConstraint("attempt_number > 0 AND (duration_ms IS NULL OR duration_ms >= 0)", name="ck_af_attempt_values"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    step_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_steps.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(64))
    error_message: Mapped[str | None] = mapped_column(Text)


class WorkflowEvent(Base):
    __tablename__ = "af_workflow_events"
    __table_args__ = (
        UniqueConstraint("run_id", "sequence_number", name="uq_af_event_sequence"),
        CheckConstraint("sequence_number > 0", name="ck_af_event_sequence"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False)
    step_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("af_workflow_steps.id", ondelete="CASCADE"))
    sequence_number: Mapped[int] = mapped_column(BigInteger, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    event_data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
