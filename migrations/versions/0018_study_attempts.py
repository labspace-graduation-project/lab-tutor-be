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
            consent_versions jsonb NOT NULL
                CHECK (consent_versions ?& ARRAY['terms', 'privacy', 'research']),
            invalidated_at timestamptz,
            FOREIGN KEY (user_id, phase) REFERENCES practice_study_sessions(user_id, phase)
        )
    """)
    op.execute("CREATE INDEX ON practice_study_attempts (user_id, phase)")


def downgrade():
    # Without this table, study attempts would look like regular practice and become public.
    op.execute("LOCK TABLE practice_study_attempts IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM practice_study_attempts) THEN
                RAISE EXCEPTION 'Downgrade refused: study attempts exist';
            END IF;
        END $$
    """)
    op.drop_table("practice_study_attempts")
