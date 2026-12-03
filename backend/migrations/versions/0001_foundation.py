"""Foundation anonymous sessions and owner-isolated preferences."""
from alembic import op
import sqlalchemy as sa

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "af_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_token", sa.String(64), nullable=False),
        sa.Column("workspace_name", sa.String(80), nullable=False),
        sa.Column("theme", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("theme IN ('light', 'dark', 'system')", name="ck_af_session_theme"),
        sa.CheckConstraint("char_length(workspace_name) BETWEEN 1 AND 80", name="ck_af_workspace_length"),
        sa.CheckConstraint("expires_at > created_at", name="ck_af_session_expiry"),
    )
    op.create_index("ix_af_sessions_expires_at", "af_sessions", ["expires_at"])


def downgrade():
    op.drop_index("ix_af_sessions_expires_at", table_name="af_sessions")
    op.drop_table("af_sessions")
