"""Create the course catalog and its visible examples."""

import sqlalchemy as sa
from alembic import op


revision = "0001_catalog"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "courses",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("published", sa.Boolean, server_default=sa.false(), nullable=False),
        sa.Column("position", sa.Integer, server_default="0", nullable=False),
    )
    op.create_table(
        "topics",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.UniqueConstraint("course_id", "id", name="uq_topics_course_id"),
    )
    op.create_table(
        "problems",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("course_id", sa.Integer, sa.ForeignKey("courses.id"), nullable=False),
        sa.Column("topic_id", sa.Integer, nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("statement", sa.Text, nullable=False),
        sa.Column("constraints", sa.Text, nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False),
        sa.Column("starter_code_c", sa.Text, nullable=False),
        sa.Column("starter_code_cpp", sa.Text, nullable=False),
        sa.Column("published", sa.Boolean, server_default=sa.false(), nullable=False),
        sa.Column("position", sa.Integer, server_default="0", nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id", "topic_id"],
            ["topics.course_id", "topics.id"],
            name="fk_problems_course_topic",
        ),
        sa.CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="ck_problems_difficulty"),
    )
    op.create_index("ix_problems_course_id", "problems", ["course_id"])
    op.create_table(
        "visible_examples",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("problem_id", sa.Integer, sa.ForeignKey("problems.id"), nullable=False),
        sa.Column("position", sa.Integer, nullable=False),
        sa.Column("input", sa.Text, nullable=False),
        sa.Column("expected_output", sa.Text, nullable=False),
        sa.UniqueConstraint("problem_id", "position", name="uq_visible_examples_problem_position"),
    )


def downgrade() -> None:
    op.drop_table("visible_examples")
    op.drop_table("problems")
    op.drop_table("topics")
    op.drop_table("courses")
