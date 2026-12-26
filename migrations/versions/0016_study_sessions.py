"""Store private study assignments separately from published lab problems."""
from alembic import op

revision = "0016_study_sessions"
down_revision = "0015_content_digest"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE practice_study_sessions (
            user_id integer NOT NULL REFERENCES users(id),
            phase text NOT NULL CHECK (phase IN ('initial', 'follow_up')),
            task_id uuid NOT NULL,
            adult_verified_at timestamptz NOT NULL,
            started_at timestamptz,
            deadline_at timestamptz,
            closed_at timestamptz,
            close_reason text CHECK (close_reason IN ('finish', 'expired', 'passed', 'interrupted')),
            PRIMARY KEY (user_id, phase),
            UNIQUE (user_id, task_id),
            CHECK ((started_at IS NULL) = (deadline_at IS NULL)),
            CHECK (deadline_at > started_at),
            CHECK ((closed_at IS NULL) = (close_reason IS NULL)),
            CHECK (closed_at IS NULL OR
                   (started_at IS NOT NULL AND closed_at BETWEEN started_at AND deadline_at))
        )
    """)


def downgrade():
    op.drop_table("practice_study_sessions")
