from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ProblemHint(Base):
    __tablename__ = "problem_hints"
    __table_args__ = (
        CheckConstraint("level BETWEEN 1 AND 3", name="ck_problem_hints_level"),
        CheckConstraint("length(trim(hint)) > 0", name="ck_problem_hints_text"),
    )

    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"), primary_key=True)
    level: Mapped[int] = mapped_column(primary_key=True)
    hint: Mapped[str] = mapped_column(String(600))


class HintRequest(Base):
    __tablename__ = "hint_requests"
    __table_args__ = (
        CheckConstraint("level BETWEEN 1 AND 3", name="ck_hint_requests_level"),
        Index("ix_hint_requests_user_created", "user_id", "created_at"),
        Index("ix_hint_requests_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    level: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
