"""Keep the three code help steps of a study submission and how many were shown."""
from alembic import op

revision = "0020_study_hints"
down_revision = "0019_study_tasks"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE practice_study_hints (
            attempt_id uuid PRIMARY KEY REFERENCES practice_study_attempts(attempt_id) ON DELETE CASCADE,
            steps jsonb NOT NULL,
            revealed smallint NOT NULL CHECK (revealed BETWEEN 1 AND 3),
            selection text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        )
    """)


def downgrade():
    # Which help a participant saw cannot be rebuilt.
    op.execute("LOCK TABLE practice_study_hints IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM practice_study_hints) THEN
                RAISE EXCEPTION 'Downgrade refused: study hints exist';
            END IF;
        END $$
    """)
    op.drop_table("practice_study_hints")
