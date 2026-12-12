from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.auth import User
from app.models.base import Base, RecordTimestampsMixin
from app.models.catalog import Problem


class HiddenTest(RecordTimestampsMixin, Base):
    __tablename__ = "hidden_tests"
    __table_args__ = (UniqueConstraint("problem_id", "position", name="uq_hidden_tests_problem_position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey(Problem.id))
    position: Mapped[int]
    input: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)


# Legacy attempts. Judging and progress read and write practice_attempts since 0013; this table is
# kept (read-only) until the legacy tables are retired.
class Attempt(RecordTimestampsMixin, Base):
    __tablename__ = "judging_attempts"
    __table_args__ = (
        CheckConstraint("kind IN ('run', 'submission')", name="ck_judging_attempts_kind"),
        CheckConstraint("language IN ('c', 'cpp')", name="ck_judging_attempts_language"),
        CheckConstraint(
            "status IN ('queued', 'running', 'accepted', 'wrong_answer', 'time_limit', "
            "'compile_error', 'runtime_error', 'judging_error')",
            name="ck_judging_attempts_status",
        ),
        CheckConstraint(
            "(hidden_passed IS NULL AND hidden_total IS NULL) OR "
            "(kind = 'submission' AND hidden_passed IS NOT NULL AND hidden_total IS NOT NULL "
            "AND hidden_passed BETWEEN 0 AND hidden_total)",
            name="ck_judging_attempts_hidden_counts",
        ),
        Index("ix_judging_attempts_user_created", "user_id", "created_at"),
        Index("ix_judging_attempts_status_deadline", "status", "deadline_at"),
        Index(
            "ix_judging_attempts_tutor_digest_expiry", "created_at",
            postgresql_where=text("tutor_source_digest IS NOT NULL"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(User.id, ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey(Problem.id))
    kind: Mapped[str] = mapped_column(String(10))
    language: Mapped[str] = mapped_column(String(3))
    source_code: Mapped[str | None] = mapped_column(Text)
    tutor_source_digest: Mapped[str | None] = mapped_column(String(64), deferred=True)
    status: Mapped[str] = mapped_column(String(20))
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    visible_results: Mapped[list | None] = mapped_column(JSONB(none_as_null=True))
    hidden_total: Mapped[int | None]
    hidden_passed: Mapped[int | None]
