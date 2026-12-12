"""Import legacy judging attempts written after the v2 backfill, before judging and progress read v2."""

from pathlib import Path

from alembic import op


revision = "0013_judging_v2_reconcile"
down_revision = "0011_platform_catalog"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = (Path(__file__).resolve().parents[1] / "sql" / "0013_judging_v2_reconcile.sql").read_text(encoding="utf-8")
    if op.get_context().as_sql:
        op.get_context().impl.static_output(sql)
    else:
        op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade() -> None:
    raise NotImplementedError("Dropping v2 attempts could discard newer data.")
