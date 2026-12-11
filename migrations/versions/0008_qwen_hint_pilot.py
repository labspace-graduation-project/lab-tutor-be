"""Match pilot feedback to editor code and track successful code hints."""

import sqlalchemy as sa
from alembic import op


revision = "0008_qwen_hint_pilot"
down_revision = "0007_password_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("judging_attempts", sa.Column("tutor_source_digest", sa.String(64)))
    op.create_index(
        "ix_judging_attempts_tutor_digest_expiry", "judging_attempts", ["created_at"],
        postgresql_where=sa.text("tutor_source_digest IS NOT NULL"),
    )
    op.add_column("hint_requests", sa.Column("quota_slot", sa.Integer()))
    op.create_check_constraint("ck_hint_requests_quota_slot", "hint_requests", "quota_slot BETWEEN 1 AND 10")
    op.create_unique_constraint(
        "uq_hint_requests_problem_slot", "hint_requests", ["user_id", "problem_id", "quota_slot"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_hint_requests_problem_slot", "hint_requests", type_="unique")
    op.drop_constraint("ck_hint_requests_quota_slot", "hint_requests", type_="check")
    op.drop_column("hint_requests", "quota_slot")
    op.drop_index("ix_judging_attempts_tutor_digest_expiry", table_name="judging_attempts")
    op.drop_column("judging_attempts", "tutor_source_digest")
