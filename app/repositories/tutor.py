from datetime import timedelta

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.tutor import HintRequest, ProblemHint


CODE_HINT_QUOTA = 10


class HintLimitExceeded(Exception):
    pass


class HintQuotaExceeded(Exception):
    pass


def next_quota_slot(db: Session, user_id: int, problem_id: int) -> int:
    last_slot = db.scalar(
        select(func.max(HintRequest.quota_slot)).where(
            HintRequest.user_id == user_id, HintRequest.problem_id == problem_id,
        )
    ) or 0
    if last_slot >= CODE_HINT_QUOTA:
        raise HintQuotaExceeded
    return last_slot + 1


def record_request(
    db: Session, user_id: int, problem_id: int, level: int, *, code_hint: bool = False,
) -> int | None:
    # Other API processes must see this insert before claiming another slot.
    db.execute(text("SELECT pg_advisory_xact_lock(429541302)"))
    check_request_limit(db, user_id)
    slot = next_quota_slot(db, user_id, problem_id) if code_hint else None
    db.add(HintRequest(
        user_id=user_id, problem_id=problem_id, level=level, quota_slot=slot, created_at=func.clock_timestamp(),
    ))
    return CODE_HINT_QUOTA - slot if slot is not None else None


def check_request_limit(db: Session, user_id: int) -> None:
    cutoff = func.statement_timestamp() - timedelta(minutes=1)
    total, own = db.execute(
        select(func.count(), func.count().filter(HintRequest.user_id == user_id))
        .where(HintRequest.created_at >= cutoff)
    ).one()
    if total >= 120 or own >= 8:
        raise HintLimitExceeded


def authored_hint(db: Session, problem_id: int, level: int) -> str | None:
    return db.scalar(select(ProblemHint.hint).where(ProblemHint.problem_id == problem_id, ProblemHint.level == level))
