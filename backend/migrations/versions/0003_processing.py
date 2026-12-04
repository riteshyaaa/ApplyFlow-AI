"""Resume text, job inputs, versioned analysis results, materials and AI usage."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003_processing"
down_revision = "0002_workflow_engine"
branch_labels = depends_on = None


def upgrade():
    op.create_table("af_resumes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("af_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(12), nullable=False), sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("extraction_warnings", JSONB, nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("source_type IN ('pdf','txt','pasted')", name="ck_af_resume_source"))
    op.create_index("ix_af_resumes_owner_id", "af_resumes", ["owner_id"])
    op.create_table("af_analysis_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("resume_id", sa.Uuid(), sa.ForeignKey("af_resumes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("description", sa.Text(), nullable=False), sa.Column("source_url", sa.String(2000)),
        sa.Column("schema_version", sa.Integer(), nullable=False), sa.Column("continuation_key", sa.String(128)), sa.Column("continuation_fingerprint", sa.String(64)))
    op.create_index("ix_af_analysis_jobs_resume_id", "af_analysis_jobs", ["resume_id"])
    op.create_table("af_analysis_results",
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("schema_version", sa.Integer(), nullable=False), sa.Column("provider_mode", sa.String(32), nullable=False),
        sa.Column("profile", JSONB, nullable=False), sa.Column("requirements", JSONB, nullable=False), sa.Column("compatibility", JSONB, nullable=False))
    op.create_table("af_generated_materials",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("material_type", sa.String(40), nullable=False), sa.Column("content", sa.Text(), nullable=False),
        sa.Column("evidence_ids", JSONB, nullable=False), sa.Column("claims", JSONB, nullable=False),
        sa.Column("warnings", JSONB, nullable=False), sa.Column("requires_user_input", sa.Boolean(), nullable=False),
        sa.Column("generation_metadata", JSONB, nullable=False),
        sa.UniqueConstraint("run_id", "material_type", name="uq_af_material_run_type"))
    op.create_index("ix_af_generated_materials_run_id", "af_generated_materials", ["run_id"])
    op.create_table("af_provider_calls",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("operation", sa.String(64), nullable=False), sa.Column("provider", sa.String(24), nullable=False),
        sa.Column("model", sa.String(80), nullable=False), sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False), sa.Column("duration_ms", sa.Integer()), sa.Column("token_usage", JSONB),
        sa.Column("error_code", sa.String(64)), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("attempt_number > 0", name="ck_af_provider_attempt"))
    op.create_index("ix_af_provider_calls_run_id", "af_provider_calls", ["run_id"])


def downgrade():
    for name in ("af_provider_calls", "af_generated_materials", "af_analysis_results", "af_analysis_jobs", "af_resumes"):
        op.drop_table(name)
