from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.tutor import HintRequest, ProblemHint


CODE_HINT_QUOTA = 10


class HintLimitExceeded(Exception):
    pass


class HintQuotaExceeded(Exception):
    pass


def last_slot(db: Session, user_id: int, problem_id: int) -> int | None:
    return db.scalar(
        text("""
            SELECT greatest(
                (SELECT max(quota_slot) FROM hint_requests WHERE user_id=:uid AND problem_id=:pid),
                (SELECT max(quota_slot) FROM code_hint_usage WHERE user_id=:uid AND unit_id=:pid)
            )
        """),
        {"uid": user_id, "pid": problem_id},
    )


def quota_left(slot: int | None) -> int | None:
    return None if slot is None else CODE_HINT_QUOTA - slot


def next_quota_slot(db: Session, user_id: int, problem_id: int) -> int:
    used = last_slot(db, user_id, problem_id) or 0
    if used >= CODE_HINT_QUOTA:
        raise HintQuotaExceeded
    return used + 1


class RequestKeyConflict(Exception):
    pass


def saved_reply(db: Session, user_id: int, request_id: UUID, problem_id: int, level: int) -> HintRequest | None:
    saved = db.scalar(select(HintRequest).where(HintRequest.user_id == user_id, HintRequest.request_id == request_id))
    if saved is not None and (saved.problem_id, saved.level) != (problem_id, level):
        raise RequestKeyConflict
    return saved


def record_request(
    db: Session, user_id: int, problem_id: int, level: int, *, code_hint: bool = False,
    request_id: UUID | None = None, reply: str | None = None, reply_source: str | None = None,
) -> tuple[int | None, str | None, str | None]:
    """Return (quota_remaining, reply, source); a retried request_id returns the saved reply and no new slot."""
    # Other API processes must see this insert before claiming another slot.
    db.execute(text("SELECT pg_advisory_xact_lock(429541302)"))
    if request_id is not None:
        saved = saved_reply(db, user_id, request_id, problem_id, level)
        if saved is not None:
            return quota_left(saved.quota_slot), saved.reply, saved.reply_source
    check_request_limit(db, user_id)
    slot = next_quota_slot(db, user_id, problem_id) if code_hint else None
    keyed = request_id is not None
    db.add(HintRequest(
        user_id=user_id, problem_id=problem_id, level=level, quota_slot=slot, created_at=func.clock_timestamp(),
        request_id=request_id if keyed else None, reply=reply if keyed else None,
        reply_source=reply_source if keyed else None,
    ))
    return quota_left(slot), reply, reply_source


def check_request_limit(db: Session, user_id: int) -> None:
    cutoff = func.statement_timestamp() - timedelta(minutes=1)
    total, own = db.execute(
        select(func.count(), func.count().filter(HintRequest.user_id == user_id))
        .where(HintRequest.created_at >= cutoff)
    ).one()
    if total >= 120 or own >= 8:
        raise HintLimitExceeded


def history(db: Session, user_id: int, problem_id: int) -> list[HintRequest]:
    """The latest row for each level, lowest level first."""
    return list(db.scalars(
        select(HintRequest).where(HintRequest.user_id == user_id, HintRequest.problem_id == problem_id)
        .distinct(HintRequest.level).order_by(HintRequest.level, HintRequest.id.desc())
    ))


def highest_level(db: Session, user_id: int, problem_id: int) -> int:
    return db.scalar(
        select(func.max(HintRequest.level)).where(
            HintRequest.user_id == user_id, HintRequest.problem_id == problem_id,
        )
    ) or 0


def authored_hint(db: Session, problem_id: int, level: int) -> str | None:
    return db.scalar(select(ProblemHint.hint).where(ProblemHint.problem_id == problem_id, ProblemHint.level == level))
