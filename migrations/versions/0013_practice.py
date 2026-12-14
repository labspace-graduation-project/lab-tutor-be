"""Create isolated practice and consent records without importing V1 activity."""

from pathlib import Path

from alembic import op


revision = "0013_practice"
down_revision = "0012_hint_replies"
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql = (Path(__file__).resolve().parents[1] / "sql" / "0013_practice.sql").read_text(encoding="utf-8")
    if op.get_context().as_sql:
        op.get_context().impl.static_output(sql)
    else:
        op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def downgrade() -> None:
    op.drop_table("practice_skill_events")
    op.drop_table("practice_skill_status")
    op.drop_table("practice_guided_practice")
    op.drop_table("practice_assessment_attempts")
    op.drop_table("practice_assessment_problems")
    op.drop_table("practice_assessments")
    op.drop_table("practice_chat_modes")
    op.drop_table("practice_consents")
    op.drop_table("practice_mistake_detections")
    op.drop_table("practice_diagnostic_patterns")
    op.drop_table("practice_lesson_completions")
    op.drop_table("practice_lessons")
    op.drop_table("practice_mistake_types")
    op.drop_table("practice_check_answers")
    op.drop_table("practice_check_items")
    op.drop_table("practice_skill_problems")
    op.drop_table("practice_skills")
