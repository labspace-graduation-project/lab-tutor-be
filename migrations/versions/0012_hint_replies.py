"""Save each code-hint reply with its quota slot so a retried request reuses it."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "0012_hint_replies"
down_revision = "0011_platform_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("hint_requests", sa.Column("request_id", postgresql.UUID(as_uuid=True)))
    op.add_column("hint_requests", sa.Column("reply", sa.String(600)))
    op.add_column("hint_requests", sa.Column("reply_source", sa.String(10)))
    op.create_unique_constraint("uq_hint_requests_request_id", "hint_requests", ["user_id", "request_id"])
    op.create_check_constraint(
        "ck_hint_requests_reply_pair", "hint_requests",
        "(request_id IS NULL) = (reply IS NULL) AND (reply IS NULL) = (reply_source IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_hint_requests_reply_pair", "hint_requests", type_="check")
    op.drop_constraint("uq_hint_requests_request_id", "hint_requests", type_="unique")
    op.drop_column("hint_requests", "reply_source")
    op.drop_column("hint_requests", "reply")
    op.drop_column("hint_requests", "request_id")
