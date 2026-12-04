import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.models import Base, utcnow


class ResumeRecord(Base):
    __tablename__ = "af_resumes"
    __table_args__ = (CheckConstraint("source_type IN ('pdf','txt','pasted')", name="ck_af_resume_source"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_sessions.id", ondelete="CASCADE"), index=True)
    source_type: Mapped[str] = mapped_column(String(12))
    extracted_text: Mapped[str] = mapped_column(Text)
    extraction_warnings: Mapped[list] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AnalysisJob(Base):
    __tablename__ = "af_analysis_jobs"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), unique=True)
    resume_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_resumes.id", ondelete="CASCADE"), index=True)
    description: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String(2000))
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    continuation_key: Mapped[str | None] = mapped_column(String(128))
    continuation_fingerprint: Mapped[str | None] = mapped_column(String(64))


class AnalysisResultRecord(Base):
    __tablename__ = "af_analysis_results"
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), primary_key=True)
    schema_version: Mapped[int] = mapped_column(Integer, default=1)
    provider_mode: Mapped[str] = mapped_column(String(32))
    profile: Mapped[dict] = mapped_column(JSONB)
    requirements: Mapped[dict] = mapped_column(JSONB)
    compatibility: Mapped[dict] = mapped_column(JSONB)


class GeneratedMaterial(Base):
    __tablename__ = "af_generated_materials"
    __table_args__ = (UniqueConstraint("run_id", "material_type", name="uq_af_material_run_type"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), index=True)
    material_type: Mapped[str] = mapped_column(String(40))
    content: Mapped[str] = mapped_column(Text)
    evidence_ids: Mapped[list] = mapped_column(JSONB)
    claims: Mapped[list] = mapped_column(JSONB)
    warnings: Mapped[list] = mapped_column(JSONB)
    requires_user_input: Mapped[bool]
    generation_metadata: Mapped[dict] = mapped_column(JSONB)


class ProviderCall(Base):
    __tablename__ = "af_provider_calls"
    __table_args__ = (CheckConstraint("attempt_number > 0", name="ck_af_provider_attempt"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), index=True)
    operation: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(80))
    attempt_number: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="REQUESTED")
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    token_usage: Mapped[dict | None] = mapped_column(JSONB)
    error_code: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
