"""Create the judging queue and private hidden tests."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB


revision = "0003_judging"
down_revision = "0002_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "hidden_tests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("problem_id", sa.Integer, sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("input", sa.Text, nullable=False),
        sa.Column("expected_output", sa.Text, nullable=False),
        sa.UniqueConstraint("problem_id", "position", name="uq_hidden_tests_problem_position"),
    )
    op.create_table(
        "judging_attempts",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("problem_id", sa.Integer, sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("language", sa.String(3), nullable=False),
        sa.Column("source_code", sa.Text),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("visible_results", JSONB(none_as_null=True)),
        sa.Column("hidden_total", sa.Integer),
        sa.Column("hidden_passed", sa.Integer),
        sa.CheckConstraint("kind IN ('run', 'submission')", name="ck_judging_attempts_kind"),
        sa.CheckConstraint("language IN ('c', 'cpp')", name="ck_judging_attempts_language"),
    )
    op.create_index("ix_judging_attempts_user_created", "judging_attempts", ["user_id", "created_at"])
    op.create_index("ix_judging_attempts_status_deadline", "judging_attempts", ["status", "deadline_at"])


def downgrade() -> None:
    op.drop_table("judging_attempts")
    op.drop_table("hidden_tests")
