from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin


class ProblemHint(CreatedAtMixin, Base):
    __tablename__ = "problem_hints"
    __table_args__ = (
        CheckConstraint("level BETWEEN 1 AND 3", name="ck_problem_hints_level"),
        CheckConstraint("length(trim(hint)) > 0", name="ck_problem_hints_text"),
    )

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    level: Mapped[int] = mapped_column(primary_key=True)
    hint: Mapped[str] = mapped_column(String(600))


class HintRequest(CreatedAtMixin, Base):
    __tablename__ = "hint_requests"
    __table_args__ = (
        CheckConstraint("level BETWEEN 1 AND 3", name="ck_hint_requests_level"),
        CheckConstraint("quota_slot BETWEEN 1 AND 10", name="ck_hint_requests_quota_slot"),
        UniqueConstraint("user_id", "problem_id", "quota_slot", name="uq_hint_requests_problem_slot"),
        UniqueConstraint("user_id", "request_id", name="uq_hint_requests_request_id"),
        CheckConstraint(
            "(request_id IS NULL) = (reply IS NULL) AND (reply IS NULL) = (reply_source IS NULL)",
            name="ck_hint_requests_reply_pair",
        ),
        Index("ix_hint_requests_user_created", "user_id", "created_at"),
        Index("ix_hint_requests_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    level: Mapped[int]
    quota_slot: Mapped[int | None]
    request_id: Mapped[UUID | None]
    reply: Mapped[str | None] = mapped_column(String(600))
    reply_source: Mapped[str | None] = mapped_column(String(10))
