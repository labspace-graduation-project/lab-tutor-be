"""Create authored hints and user-scoped hint activity."""

import sqlalchemy as sa
from alembic import op


revision = "0004_tutor"
down_revision = "0003_judging"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "problem_hints",
        sa.Column("problem_id", sa.Integer, sa.ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("level", sa.Integer, primary_key=True),
        sa.Column("hint", sa.String(600), nullable=False),
        sa.CheckConstraint("level BETWEEN 1 AND 3", name="ck_problem_hints_level"),
        sa.CheckConstraint("length(trim(hint)) > 0", name="ck_problem_hints_text"),
    )
    op.create_table(
        "hint_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("problem_id", sa.Integer, sa.ForeignKey("problems.id", ondelete="CASCADE"), nullable=False),
        sa.Column("level", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("level BETWEEN 1 AND 3", name="ck_hint_requests_level"),
    )
    op.create_index("ix_hint_requests_user_created", "hint_requests", ["user_id", "created_at"])
    op.create_index("ix_hint_requests_created_at", "hint_requests", ["created_at"])


def downgrade() -> None:
    op.drop_table("hint_requests")
    op.drop_table("problem_hints")
