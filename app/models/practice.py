from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


# Read model for the platform v2 table. Writes go through app.repositories.judging, and the
# migrations own the schema, so only the columns the API reads are declared here.
ATTEMPT_MODE = ENUM("run", "submission", name="attempt_mode", create_type=False)
EVALUATION_STATE = ENUM("queued", "running", "completed", "failed", name="evaluation_state", create_type=False)
PRACTICE_OUTCOME = ENUM("passed", "needs_work", name="practice_outcome", create_type=False)


class PracticeAttempt(Base):
    __tablename__ = "practice_attempts"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[int]
    unit_id: Mapped[int]
    mode: Mapped[str] = mapped_column(ATTEMPT_MODE)
    runtime_key: Mapped[str | None] = mapped_column(String(50))
    state: Mapped[str] = mapped_column(EVALUATION_STATE)
    outcome: Mapped[str | None] = mapped_column(PRACTICE_OUTCOME)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
