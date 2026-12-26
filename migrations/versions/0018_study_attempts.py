"""Tie judging attempts to a study session so consent can stop them."""
from alembic import op

revision = "0018_study_attempts"
down_revision = "0017_consent_receipts"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE practice_study_attempts (
            attempt_id uuid PRIMARY KEY REFERENCES judging_attempts(id) ON DELETE CASCADE,
            user_id integer NOT NULL,
            phase text NOT NULL,
            invalidated_at timestamptz,
            FOREIGN KEY (user_id, phase) REFERENCES practice_study_sessions(user_id, phase)
        )
    """)
    op.execute("CREATE INDEX ON practice_study_attempts (user_id, phase)")


def downgrade():
    op.drop_table("practice_study_attempts")
