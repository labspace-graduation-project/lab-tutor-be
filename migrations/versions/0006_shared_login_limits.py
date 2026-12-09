"""Share the sign-in rate limit across API processes."""

import sqlalchemy as sa
from alembic import op


revision = "0006_shared_login_limits"
down_revision = "0005_record_timestamps"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "login_rate_counters",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("login_rate_counters")
