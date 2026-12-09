"""Add record timestamps and enforce judging result invariants."""

import sqlalchemy as sa
from alembic import op


revision = "0005_record_timestamps"
down_revision = "0004_tutor"
branch_labels = None
depends_on = None

CONTENT_TABLES = ("courses", "topics", "problems", "visible_examples", "hidden_tests")
MUTABLE_TABLES = (*CONTENT_TABLES, "users", "judging_attempts")
MISSING_CREATED_AT = (*CONTENT_TABLES, "browser_sessions", "problem_hints")
TRIGGER_NAME = "lab_tutor_record_timestamps"


def upgrade() -> None:
    for table in MISSING_CREATED_AT:
        op.add_column(
            table,
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )

    op.execute("""
        CREATE FUNCTION lab_tutor_record_timestamps() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.created_at := OLD.created_at;
            NEW.updated_at := clock_timestamp();
            RETURN NEW;
        END;
        $$
    """)
    for table in MUTABLE_TABLES:
        op.add_column(
            table,
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.execute(f"""
            CREATE TRIGGER {TRIGGER_NAME}
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION lab_tutor_record_timestamps()
        """)

    op.create_check_constraint(
        "ck_judging_attempts_status",
        "judging_attempts",
        "status IN ('queued', 'running', 'accepted', 'wrong_answer', 'time_limit', "
        "'compile_error', 'runtime_error', 'judging_error')",
    )
    op.create_check_constraint(
        "ck_judging_attempts_hidden_counts",
        "judging_attempts",
        "(hidden_passed IS NULL AND hidden_total IS NULL) OR "
        "(kind = 'submission' AND hidden_passed IS NOT NULL AND hidden_total IS NOT NULL "
        "AND hidden_passed BETWEEN 0 AND hidden_total)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_judging_attempts_hidden_counts", "judging_attempts", type_="check")
    op.drop_constraint("ck_judging_attempts_status", "judging_attempts", type_="check")
    for table in MUTABLE_TABLES:
        op.execute(f"DROP TRIGGER {TRIGGER_NAME} ON {table}")
        op.drop_column(table, "updated_at")
    op.execute("DROP FUNCTION lab_tutor_record_timestamps()")
    for table in MISSING_CREATED_AT:
        op.drop_column(table, "created_at")
