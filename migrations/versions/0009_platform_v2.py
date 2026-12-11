"""Create the platform v2 PostgreSQL schema alongside the DSA tables."""

from pathlib import Path

from alembic import op


revision = "0009_platform_v2"
down_revision = "0008_qwen_hint_pilot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = (Path(__file__).resolve().parents[1] / "sql" / "0009_platform_v2.sql").read_text(encoding="utf-8")
    if op.get_context().as_sql:
        op.get_context().impl.static_output(sql)
    else:
        op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade() -> None:
    raise RuntimeError("Restore a pre-v2 backup to downgrade without discarding platform data.")
