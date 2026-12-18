"""Make identical Range Sum imports safe to retry."""
import sqlalchemy as sa
from alembic import op

revision = "0015_content_digest"
down_revision = "0014_practice_activity_requests"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("practice_skills", sa.Column("content_digest", sa.String(64)))


def downgrade():
    op.drop_column("practice_skills", "content_digest")
