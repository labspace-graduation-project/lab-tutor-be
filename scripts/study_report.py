"""Count pilot outcomes for the descriptive report. Prints totals only: no account IDs, names, code or feedback."""
import json
from collections import Counter

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.repositories import study


def outcome(phase, row, initial, now):
    if row.started_at is None:
        window = study.follow_up_window(initial, now) if phase == "follow_up" else None
        return "missed" if window and now >= window[1] else "not_started"
    if row.close_reason:
        return row.close_reason
    return "expired" if now >= row.deadline_at else "open"


def report(db):
    now = db.scalar(text("SELECT clock_timestamp()"))
    people = db.scalars(text("SELECT DISTINCT user_id FROM practice_study_sessions")).all()
    withdrew = {uid for uid in people
                if any(row.withdrawn_at and row.type != "ai_training" for row in study.history(db, uid))}
    # Correct means a judged submission passed, even if Finish or the deadline closed the session first.
    work = {(row.user_id, row.phase): row for row in db.execute(text("""
        SELECT s.user_id, s.phase, count(*) AS submissions, bool_or(a.status = 'accepted') AS correct,
               count(h.attempt_id) AS hint_sets, coalesce(sum(h.revealed), 0) AS hint_steps
        FROM practice_study_attempts s JOIN judging_attempts a ON a.id = s.attempt_id
        LEFT JOIN practice_study_hints h ON h.attempt_id = s.attempt_id
        WHERE a.kind = 'submission' AND a.status NOT IN ('queued', 'running', 'judging_error')
        GROUP BY s.user_id, s.phase
    """))}
    result = {"assigned": len(people), "withdrew": len(withdrew)}
    for phase in ("initial", "follow_up"):
        states, totals = Counter(), Counter(correct=0, submissions=0, hint_sets=0, hint_steps=0)
        for uid in people:
            row = study.session(db, uid, phase)
            if uid in withdrew or row is None:
                continue
            states[outcome(phase, row, study.session(db, uid, "initial"), now)] += 1
            if done := work.get((uid, phase)):
                totals.update({key: int(getattr(done, key)) for key in totals})
        result[phase] = {"participants": states.total(), "outcomes": dict(sorted(states.items())), **totals}
    return result


if __name__ == "__main__":
    with Session(get_engine()) as session:
        print(json.dumps(report(session), indent=2))
