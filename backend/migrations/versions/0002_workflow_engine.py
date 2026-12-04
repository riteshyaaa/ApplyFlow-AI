"""Durable runs, steps, attempts and per-run ordered events."""
from alembic import op

revision = "0002_workflow_engine"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    # Explicit versioned table snapshots are frozen in this revision below.
    import sqlalchemy as sa
    from sqlalchemy.dialects.postgresql import JSONB

    op.create_table("af_workflow_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("af_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workflow_type", sa.String(48), nullable=False), sa.Column("workflow_version", sa.Integer(), nullable=False),
        sa.Column("queue_name", sa.String(80), nullable=False), sa.Column("status", sa.String(24), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False), sa.Column("request_fingerprint", sa.String(64), nullable=False),
        sa.Column("input_data", JSONB, nullable=False), sa.Column("configuration", JSONB, nullable=False), sa.Column("final_result", JSONB),
        *[sa.Column(name, sa.DateTime(timezone=True), nullable=name in {"started_at", "completed_at", "lease_expires_at", "heartbeat_at", "next_attempt_at"}) for name in ["created_at", "started_at", "completed_at", "updated_at", "lease_expires_at", "heartbeat_at", "next_attempt_at"]],
        sa.Column("lease_owner", sa.String(128)), sa.Column("lease_generation", sa.Integer(), nullable=False),
        sa.Column("cancellation_requested", sa.Boolean(), nullable=False),
        sa.Column("error_code", sa.String(64)), sa.Column("error_message", sa.Text()), sa.Column("last_event_sequence", sa.BigInteger(), nullable=False),
        sa.UniqueConstraint("owner_id", "idempotency_key", name="uq_af_run_owner_key"),
        sa.CheckConstraint("status IN ('QUEUED','RUNNING','RETRYING','WAITING_FOR_INPUT','COMPLETED','FAILED','CANCELED','INTERRUPTED')", name="ck_af_run_status"),
        sa.CheckConstraint("lease_generation >= 0 AND last_event_sequence >= 0", name="ck_af_run_counters"),
    )
    op.create_index("ix_af_queue_claim", "af_workflow_runs", ["queue_name", "status", "next_attempt_at", "created_at"])
    op.create_index("ix_af_run_owner_created", "af_workflow_runs", ["owner_id", "created_at"])
    op.create_index("ix_af_workflow_runs_lease_expires_at", "af_workflow_runs", ["lease_expires_at"])
    op.create_table("af_workflow_steps",
        sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("run_id", sa.Uuid(), sa.ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_key", sa.String(64), nullable=False), sa.Column("step_order", sa.Integer(), nullable=False), sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False), sa.Column("cycle_attempt_count", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)), sa.Column("completed_at", sa.DateTime(timezone=True)), sa.Column("duration_ms", sa.Integer()),
        sa.Column("input_summary", sa.Text()), sa.Column("output_summary", sa.Text()), sa.Column("checkpoint_data", JSONB),
        sa.Column("error_code", sa.String(64)), sa.Column("error_message", sa.Text()),
        sa.UniqueConstraint("run_id", "step_key", name="uq_af_step_key"), sa.UniqueConstraint("run_id", "step_order", name="uq_af_step_order"),
        sa.CheckConstraint("status IN ('PENDING','RUNNING','SUCCEEDED','RETRYING','FAILED','SKIPPED','CANCELED')", name="ck_af_step_status"),
        sa.CheckConstraint("attempt_count >= 0 AND cycle_attempt_count >= 0 AND step_order >= 0", name="ck_af_step_counters"),
        sa.CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="ck_af_step_duration"),
    )
    op.create_index("ix_af_workflow_steps_run_id", "af_workflow_steps", ["run_id"])
    op.create_table("af_step_attempts",
        sa.Column("id", sa.Uuid(), primary_key=True), sa.Column("step_id", sa.Uuid(), sa.ForeignKey("af_workflow_steps.id", ondelete="CASCADE"), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False), sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False), sa.Column("completed_at", sa.DateTime(timezone=True)), sa.Column("duration_ms", sa.Integer()),
        sa.Column("error_code", sa.String(64)), sa.Column("error_message", sa.Text()),
        sa.UniqueConstraint("step_id", "attempt_number", name="uq_af_attempt_number"),
        sa.CheckConstraint("status IN ('RUNNING','SUCCEEDED','FAILED','CANCELED','INTERRUPTED')", name="ck_af_attempt_status"),
        sa.CheckConstraint("attempt_number > 0 AND (duration_ms IS NULL OR duration_ms >= 0)", name="ck_af_attempt_values"),
    )
    op.create_index("ix_af_step_attempts_step_id", "af_step_attempts", ["step_id"])
    op.create_table("af_workflow_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("af_workflow_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("step_id", sa.Uuid(), sa.ForeignKey("af_workflow_steps.id", ondelete="CASCADE")),
        sa.Column("sequence_number", sa.BigInteger(), nullable=False), sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("event_data", JSONB, nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("run_id", "sequence_number", name="uq_af_event_sequence"),
        sa.CheckConstraint("sequence_number > 0", name="ck_af_event_sequence"),
    )


def downgrade():
    for table in ("af_workflow_events", "af_step_attempts", "af_workflow_steps", "af_workflow_runs"):
        op.drop_table(table)
