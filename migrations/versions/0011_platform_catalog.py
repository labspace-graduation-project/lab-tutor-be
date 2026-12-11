"""Import missing DSA catalog entries for the public catalog cutover."""

from pathlib import Path

from alembic import op


revision = "0011_platform_catalog"
down_revision = "0010_platform_v2_backfill"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = (Path(__file__).resolve().parents[1] / "sql" / "0011_platform_catalog.sql").read_text(encoding="utf-8")
    if op.get_context().as_sql:
        op.get_context().impl.static_output(sql)
    else:
        op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade() -> None:
    op.execute("DROP FUNCTION platform_import_missing_dsa_catalog()")
