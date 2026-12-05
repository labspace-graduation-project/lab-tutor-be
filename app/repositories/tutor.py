from datetime import timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.tutor import HintRequest, ProblemHint


class HintLimitExceeded(Exception):
    pass


def record_request(db: Session, user_id: int, problem_id: int, level: int) -> None:
    # Other API processes must see this insert before claiming another slot.
    db.execute(text("SELECT pg_advisory_xact_lock(429541302)"))
    cutoff = func.statement_timestamp() - timedelta(minutes=1)
    total, own = db.execute(
        select(func.count(), func.count().filter(HintRequest.user_id == user_id))
        .where(HintRequest.created_at >= cutoff)
    ).one()
    if total >= 120 or own >= 8:
        raise HintLimitExceeded
    db.add(HintRequest(user_id=user_id, problem_id=problem_id, level=level, created_at=func.clock_timestamp()))


def authored_hint(db: Session, problem_id: int, level: int) -> str | None:
    return db.scalar(select(ProblemHint.hint).where(ProblemHint.problem_id == problem_id, ProblemHint.level == level))
