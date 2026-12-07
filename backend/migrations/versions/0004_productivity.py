"""Owner-scoped application tracking and editable material versions."""
from alembic import op
import sqlalchemy as sa


revision = "0004_productivity"
down_revision = "0003_processing"
branch_labels = depends_on = None

APPLICATION_STATUSES = "'SAVED','PREPARING','APPLIED','INTERVIEWING','OFFER','REJECTED','WITHDRAWN'"


def upgrade():
    op.create_table(
        "af_applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("af_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_run_id",
            sa.Uuid(),
            sa.ForeignKey("af_workflow_runs.id", ondelete="SET NULL"),
        ),
        sa.Column("source_provider_mode", sa.String(32), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("idempotency_fingerprint", sa.String(64), nullable=False),
        sa.Column("company", sa.String(160)),
        sa.Column("role_title", sa.String(160), nullable=False),
        sa.Column("location", sa.String(160)),
        sa.Column("employment_type", sa.String(24)),
        sa.Column("job_url", sa.String(2000)),
        sa.Column("normalized_job_url", sa.String(2000)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("applied_date", sa.Date()),
        sa.Column("follow_up_date", sa.Date()),
        sa.Column("follow_up_note", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("compatibility_score", sa.Numeric(5, 2)),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"status IN ({APPLICATION_STATUSES})",
            name="ck_af_application_status",
        ),
        sa.CheckConstraint(
            "source_provider_mode IN ('manual', 'openai', 'deterministic_test')",
            name="ck_af_application_source_provider",
        ),
        sa.CheckConstraint("revision >= 1", name="ck_af_application_revision"),
        sa.CheckConstraint(
            "compatibility_score IS NULL OR compatibility_score BETWEEN 0 AND 100",
            name="ck_af_application_score",
        ),
        sa.UniqueConstraint("owner_id", "idempotency_key", name="uq_af_application_owner_key"),
        sa.UniqueConstraint("owner_id", "source_run_id", name="uq_af_application_owner_run"),
    )
    op.create_index(
        "uq_af_application_owner_active_url",
        "af_applications",
        ["owner_id", "normalized_job_url"],
        unique=True,
        postgresql_where=sa.text(
            "normalized_job_url IS NOT NULL AND archived_at IS NULL"
        ),
    )
    op.create_index(
        "ix_af_application_owner_archive_status_updated",
        "af_applications",
        ["owner_id", "archived_at", "status", "updated_at"],
    )
    op.create_index(
        "ix_af_application_owner_follow_up",
        "af_applications",
        ["owner_id", "follow_up_date"],
    )
    op.create_index(
        "ix_af_application_owner_applied_date",
        "af_applications",
        ["owner_id", "applied_date"],
    )
    op.create_index(
        "ix_af_application_owner_score",
        "af_applications",
        ["owner_id", "compatibility_score"],
    )

    op.create_table(
        "af_application_status_history",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Uuid(),
            sa.ForeignKey("af_applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("af_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("previous_status", sa.String(20)),
        sa.Column("new_status", sa.String(20), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"previous_status IS NULL OR previous_status IN ({APPLICATION_STATUSES})",
            name="ck_af_application_history_previous",
        ),
        sa.CheckConstraint(
            f"new_status IN ({APPLICATION_STATUSES})",
            name="ck_af_application_history_new",
        ),
    )
    op.create_index(
        "ix_af_application_history_app_changed",
        "af_application_status_history",
        ["application_id", "changed_at"],
    )
    op.create_index(
        "ix_af_application_history_owner_changed",
        "af_application_status_history",
        ["owner_id", "changed_at"],
    )

    op.create_table(
        "af_material_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "generated_material_id",
            sa.Uuid(),
            sa.ForeignKey("af_generated_materials.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("af_sessions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("is_reset", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("revision > 1", name="ck_af_material_version_revision"),
        sa.UniqueConstraint(
            "generated_material_id",
            "revision",
            name="uq_af_material_version_revision",
        ),
    )
    op.create_index(
        "ix_af_material_version_owner_material",
        "af_material_versions",
        ["owner_id", "generated_material_id", "revision"],
    )


def downgrade():
    op.drop_table("af_material_versions")
    op.drop_table("af_application_status_history")
    op.drop_table("af_applications")
