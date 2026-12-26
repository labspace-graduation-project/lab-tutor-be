"""Keep successful consent request keys even when the grant already exists."""
from alembic import op

revision = "0017_consent_receipts"
down_revision = "0016_study_sessions"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE practice_consent_receipts (
            user_id integer NOT NULL REFERENCES users(id),
            request_id uuid NOT NULL,
            action text NOT NULL CHECK (action IN ('accept', 'withdraw')),
            consent_id bigint NOT NULL REFERENCES practice_consents(id) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (user_id, request_id, action)
        )
    """)
    op.execute("""
        INSERT INTO practice_consent_receipts (user_id, request_id, action, consent_id, created_at)
        SELECT user_id, acceptance_request_id, 'accept', id, accepted_at FROM practice_consents
        UNION ALL
        SELECT user_id, withdrawal_request_id, 'withdraw', id, withdrawn_at
        FROM practice_consents WHERE withdrawn_at IS NOT NULL
    """)
    op.execute("CREATE INDEX ON practice_consent_receipts (user_id, created_at)")


def downgrade():
    op.drop_table("practice_consent_receipts")
