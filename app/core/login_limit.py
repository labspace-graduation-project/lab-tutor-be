from datetime import timedelta
from hashlib import sha256
from math import ceil

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from app.models.auth import LoginRateCounter


WINDOW_SECONDS = 60
MAX_PER_CLIENT = 15
MAX_TOTAL = 120
TOTAL_KEY = "global"


def retry_after(db: Session, client: str) -> int | None:
    """Reserve a slot across API processes before checking the credential."""
    client_key = sha256(client.encode("utf-8")).hexdigest()
    db.execute(text("SELECT pg_advisory_xact_lock(429541304)"))
    now = db.scalar(select(func.clock_timestamp()))
    db.execute(delete(LoginRateCounter).where(LoginRateCounter.expires_at <= now))
    counters = {
        counter.key: counter
        for counter in db.scalars(
            select(LoginRateCounter).where(LoginRateCounter.key.in_((TOTAL_KEY, client_key)))
        )
    }
    total = counters.get(TOTAL_KEY)
    expires_at = total.expires_at if total else now + timedelta(seconds=WINDOW_SECONDS)
    for key, maximum in ((TOTAL_KEY, MAX_TOTAL), (client_key, MAX_PER_CLIENT)):
        counter = counters.get(key)
        if counter is not None and counter.attempts >= maximum:
            db.commit()
            return max(1, ceil((expires_at - now).total_seconds()))

    for key in (TOTAL_KEY, client_key):
        counter = counters.get(key)
        if counter is None:
            db.add(LoginRateCounter(key=key, expires_at=expires_at, attempts=1))
        else:
            counter.attempts += 1
    db.commit()
    return None
