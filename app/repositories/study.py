from datetime import timedelta

from sqlalchemy import text


def lock_participant(db, uid):
    # Consent changes and both session phases share a single lock.
    db.execute(text("SELECT id FROM users WHERE id=:uid FOR NO KEY UPDATE"), {"uid": uid})


def history(db, uid):
    return db.execute(text("""
        SELECT id, consent_type AS type, version, accepted_at, withdrawn_at
        FROM practice_consents WHERE user_id=:uid ORDER BY id
    """), {"uid": uid}).mappings().all()


def eligible(records, versions):
    # The dedicated pilot is single-use. A fresh grant cannot undo explicit withdrawal.
    if any(row.withdrawn_at and row.type in versions for row in records):
        return False
    active = {(row.type, row.version) for row in records if row.withdrawn_at is None}
    return bool(versions) and versions.items() <= active


def session(db, uid, phase):
    return db.execute(text("""
        SELECT started_at, deadline_at, closed_at, close_reason FROM practice_study_sessions
        WHERE user_id=:uid AND phase=:phase AND adult_verified_at <= statement_timestamp()
    """), {"uid": uid, "phase": phase}).mappings().one_or_none()


def follow_up_window(initial, now):
    if not initial or not initial.started_at:
        return None
    close = initial.closed_at or initial.deadline_at
    if close > now or initial.close_reason == "interrupted":
        return None
    return close + timedelta(hours=72), close + timedelta(hours=96)


def transition(db, uid, phase, action, duration):
    """Call with the participant locked. A retry never resets the session timer."""
    row = session(db, uid, phase)
    if row is None:
        return None
    now = db.scalar(text("SELECT clock_timestamp()"))
    params = {"uid": uid, "phase": phase, "now": now}
    if row.started_at is None:
        deadline = now + timedelta(minutes=duration)
        if phase == "follow_up":
            window = follow_up_window(session(db, uid, "initial"), now)
            if not window or now < window[0]:
                return {"state": "locked"}
            if now >= window[1]:
                return {"state": "missed"}
            deadline = min(deadline, window[1])
        if action != "start":
            return {"state": "ready"}
        db.execute(text("""
            UPDATE practice_study_sessions SET started_at=:now, deadline_at=:deadline
            WHERE user_id=:uid AND phase=:phase
        """), {**params, "deadline": deadline})
        row = session(db, uid, phase)
    if action == "status" and not row.closed_at and now >= row.deadline_at:
        return {"state": "expired", "language": "cpp", "started_at": row.started_at,
                "deadline_at": row.deadline_at, "closed_at": row.deadline_at}
    if not row.closed_at and (now >= row.deadline_at or action == "finish"):
        expired = now >= row.deadline_at
        db.execute(text("""
            UPDATE practice_study_sessions SET closed_at=:closed, close_reason=:reason
            WHERE user_id=:uid AND phase=:phase
        """), {**params, "closed": min(now, row.deadline_at), "reason": "expired" if expired else "finish"})
        row = session(db, uid, phase)
    return {"state": row.close_reason or "open", "language": "cpp",
            "started_at": row.started_at, "deadline_at": row.deadline_at, "closed_at": row.closed_at}
