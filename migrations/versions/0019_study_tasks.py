"""Name the private problem behind each study task and record when an attempt was received."""
from alembic import op

revision = "0019_study_tasks"
down_revision = "0018_study_attempts"
branch_labels = None
depends_on = None


def upgrade():
    # The problem itself must stay unpublished. The study routes refuse a published one.
    op.execute("""
        CREATE TABLE practice_study_tasks (
            id uuid PRIMARY KEY,
            problem_id integer NOT NULL UNIQUE REFERENCES problems(id)
        )
    """)
    op.execute("""
        ALTER TABLE practice_study_attempts
            ADD COLUMN received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            ADD COLUMN request_id uuid NOT NULL DEFAULT gen_random_uuid(),
            ADD COLUMN request_digest text NOT NULL DEFAULT '',
            ADD UNIQUE (user_id, request_id)
    """)


def downgrade():
    # Task links, receipt times and request keys of live attempts cannot be rebuilt.
    op.execute("LOCK TABLE practice_study_attempts IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM practice_study_attempts) THEN
                RAISE EXCEPTION 'Downgrade refused: study attempts exist';
            END IF;
        END $$
    """)
    op.execute("""
        ALTER TABLE practice_study_attempts
            DROP COLUMN received_at, DROP COLUMN request_id, DROP COLUMN request_digest
    """)
    op.drop_table("practice_study_tasks")
