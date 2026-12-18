"""Store bounded practice write outcomes for safe retries and rate limits."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014_practice_activity_requests"
down_revision = "0013_practice"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "practice_activity_requests",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("request_id", sa.Uuid, primary_key=True),
        sa.Column("activity", sa.String(6), nullable=False),
        sa.Column("body_digest", sa.String(64), nullable=False),
        sa.Column("result", postgresql.JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_practice_activity_rate", "practice_activity_requests", ["user_id", "activity", "created_at"]
    )


def downgrade() -> None:
    op.drop_table("practice_activity_requests")
