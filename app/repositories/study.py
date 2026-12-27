import json
from datetime import timedelta

from sqlalchemy import text

SUBMISSION_LIMIT = 5  # per session, docs/evaluation-plan.md


def lock_participant(db, uid):
    # Consent changes and both session phases share a single lock.
    db.execute(text("SELECT id FROM users WHERE id=:uid FOR NO KEY UPDATE"), {"uid": uid})


def in_timed_session(db, uid):
    return db.scalar(text("""
        SELECT EXISTS (
            SELECT 1 FROM practice_study_sessions
            WHERE user_id = :uid AND closed_at IS NULL
              AND started_at <= statement_timestamp() AND deadline_at > statement_timestamp()
        ) AND NOT EXISTS (
            SELECT 1 FROM practice_consents
            WHERE user_id = :uid AND consent_type IN ('terms', 'privacy', 'research')
              AND withdrawn_at IS NOT NULL
        )
    """), {"uid": uid})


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


def link_attempt(db, attempt_id, uid, phase, versions, received=None, request_id=None, digest=""):
    """Tie a new attempt to the notices accepted for it. Call with the participant locked."""
    if not eligible(history(db, uid), versions):
        raise ValueError("Study consent required")
    db.execute(text("""
        INSERT INTO practice_study_attempts
            (attempt_id, user_id, phase, consent_versions, received_at, request_id, request_digest)
        VALUES (:aid, :uid, :phase, CAST(:versions AS jsonb), coalesce(:received, clock_timestamp()),
                coalesce(:request_id, gen_random_uuid()), :digest)
    """), {"aid": attempt_id, "uid": uid, "phase": phase, "versions": json.dumps(versions),
           "received": received, "request_id": request_id, "digest": digest})


def task(db, uid, phase):
    """The participant's private problem. A published one would leak through regular practice, so it is refused."""
    return db.execute(text("""
        SELECT p.id, p.title, p.statement, p.constraints, p.starter_code_cpp
        FROM practice_study_sessions s JOIN practice_study_tasks t ON t.id = s.task_id
        JOIN problems p ON p.id = t.problem_id AND NOT p.published
        WHERE s.user_id = :uid AND s.phase = :phase
    """), {"uid": uid, "phase": phase}).mappings().one_or_none()


def is_private_task(db, attempt_id, problem_id):
    return db.scalar(text("""
        SELECT 1 FROM practice_study_attempts a
        JOIN practice_study_sessions s ON s.user_id = a.user_id AND s.phase = a.phase
        JOIN practice_study_tasks t ON t.id = s.task_id
        WHERE a.attempt_id = :aid AND t.problem_id = :pid
    """), {"aid": attempt_id, "pid": problem_id}) is not None


def attempt(db, uid, *, attempt_id=None, request_id=None):
    return db.execute(text("""
        SELECT attempt_id, phase, request_digest FROM practice_study_attempts
        WHERE user_id = :uid AND (attempt_id = :aid OR request_id = :key)
    """), {"uid": uid, "aid": attempt_id, "key": request_id}).one_or_none()


def is_open(row, now):
    return bool(row and row.started_at and not row.closed_at and now < row.deadline_at)


def expire(db, uid):
    """End this participant's overdue attempts for good before their slots are counted as free.

    It waits for a worker holding the row, so an attempt just claimed or saved keeps its slot.
    """
    db.execute(text("""
        UPDATE judging_attempts SET status = 'judging_error', source_code = NULL
        WHERE user_id = :uid AND status IN ('queued', 'running') AND deadline_at <= clock_timestamp()
    """), {"uid": uid})


def submissions_left(db, uid, phase):
    """A pending submission holds its slot. A judge failure gives it back."""
    used = db.scalar(text("""
        SELECT count(*) FROM practice_study_attempts s JOIN judging_attempts a ON a.id = s.attempt_id
        WHERE s.user_id = :uid AND s.phase = :phase AND a.kind = 'submission' AND a.status <> 'judging_error'
          AND (a.status NOT IN ('queued', 'running') OR a.deadline_at > clock_timestamp())
    """), {"uid": uid, "phase": phase})
    return max(0, SUBMISSION_LIMIT - used)


def close_if_passed(db, attempt_id):
    """The first pass ends the session at the time it was submitted. An earlier Finish or expiry stands.

    If a later submission was judged sooner, the earlier one still sets the time.
    """
    db.execute(text("""
        UPDATE practice_study_sessions AS session SET closed_at = s.received_at, close_reason = 'passed'
        FROM practice_study_attempts s JOIN judging_attempts a ON a.id = s.attempt_id
        WHERE a.id = :aid AND a.kind = 'submission' AND a.status = 'accepted' AND s.invalidated_at IS NULL
          AND session.user_id = s.user_id AND session.phase = s.phase
          AND ((session.closed_at IS NULL AND session.deadline_at > clock_timestamp())
               OR (session.close_reason = 'passed' AND s.received_at < session.closed_at))
          AND s.received_at BETWEEN session.started_at AND session.deadline_at
    """), {"aid": attempt_id})


def latest_attempts(db, uid, phase):
    """The newest Run and Submit, so a reloaded page can show or keep polling them."""
    return dict(db.execute(text("""
        SELECT DISTINCT ON (a.kind) a.kind, a.id::text
        FROM practice_study_attempts s JOIN judging_attempts a ON a.id = s.attempt_id
        WHERE s.user_id = :uid AND s.phase = :phase AND s.invalidated_at IS NULL
        ORDER BY a.kind, s.received_at DESC
    """), {"uid": uid, "phase": phase}).tuples().all())


def misconceptions(db, attempt_id):
    rows = db.execute(text("""
        SELECT m.code, m.label FROM practice_mistake_detections d
        JOIN practice_mistake_types m ON m.id = d.mistake_type_id
        WHERE d.attempt_id = :aid AND d.state = 'detected' ORDER BY m.priority
    """), {"aid": attempt_id}).mappings()
    return [dict(row) for row in rows]


def hints(db, attempt_id):
    return db.execute(text("SELECT steps, revealed FROM practice_study_hints WHERE attempt_id = :aid"),
                      {"aid": attempt_id}).one_or_none()


def save_hints(db, attempt_id, steps, selection):
    # Two requests may have asked the model at once. The first saved answer stands.
    db.execute(text("""
        INSERT INTO practice_study_hints (attempt_id, steps, revealed, selection)
        VALUES (:aid, CAST(:steps AS jsonb), 1, :selection) ON CONFLICT DO NOTHING
    """), {"aid": attempt_id, "steps": json.dumps(steps, ensure_ascii=False), "selection": selection})


def reveal_hint(db, attempt_id, level):
    db.execute(text("""
        UPDATE practice_study_hints SET revealed = greatest(revealed, :level) WHERE attempt_id = :aid
    """), {"aid": attempt_id, "level": level})


def invalidate(db, uid, attempt_id):
    """Stop a study attempt for good after a notice change. A later consent cannot revive it."""
    params = {"uid": uid, "aid": attempt_id}
    # Take the judging row first, as the worker does. This waits for a worker holding it,
    # then applies to whatever that worker committed.
    db.execute(text("""
        UPDATE judging_attempts AS a
        SET source_code = NULL, tutor_source_digest = NULL,
            status = CASE WHEN a.status IN ('queued', 'running') THEN 'judging_error' ELSE a.status END
        FROM practice_study_attempts AS s
        WHERE s.attempt_id = a.id AND s.user_id = :uid AND a.id = :aid
    """), params)
    db.execute(text("""
        UPDATE practice_study_attempts SET invalidated_at = clock_timestamp(), request_digest = ''
        WHERE user_id = :uid AND attempt_id = :aid AND invalidated_at IS NULL
    """), params)
    # Steps may name parts of the participant's code. The count of steps shown stays.
    db.execute(text("""
        UPDATE practice_study_hints AS h SET steps = '[]' FROM practice_study_attempts AS s
        WHERE s.attempt_id = h.attempt_id AND s.user_id = :uid AND s.attempt_id = :aid
    """), params)


def erase(db, uid):
    """Delete a withdrawn participant's results. The assignment and consent history stay, so they cannot rejoin."""
    # Judging rows go first, as in the worker. This waits for a worker saving a result, then deletes that too.
    # Study links, hints and detected mistakes follow by cascade.
    db.execute(text("""
        DELETE FROM judging_attempts AS a USING practice_study_attempts AS s
        WHERE s.attempt_id = a.id AND s.user_id = :uid
    """), {"uid": uid})
    db.execute(text("""
        UPDATE practice_study_sessions
        SET started_at = NULL, deadline_at = NULL, closed_at = NULL, close_reason = NULL WHERE user_id = :uid
    """), {"uid": uid})


def may_judge(db, attempt_id, versions, *, public_judge=False):
    """Regular practice always may. A study attempt needs its original consent to be current, or it is stopped here."""
    row = db.execute(text("""
        SELECT s.user_id, s.consent_versions, s.invalidated_at
        FROM judging_attempts a LEFT JOIN practice_study_attempts s ON s.attempt_id = a.id
        WHERE a.id = :aid
    """), {"aid": attempt_id}).one_or_none()
    if row is None:  # Withdrawal and participant removal delete the attempt.
        return False
    if row.user_id is None:
        return True
    if public_judge:
        return False
    # Accepting a newer notice covers new attempts only.
    if (row.invalidated_at is None and row.consent_versions == versions
            and eligible(history(db, row.user_id), versions)):
        return True
    invalidate(db, row.user_id, attempt_id)
    return False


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
            WHERE user_id=:uid AND phase=:phase AND closed_at IS NULL -- the worker may just have recorded a pass
        """), {**params, "closed": min(now, row.deadline_at), "reason": "expired" if expired else "finish"})
        row = session(db, uid, phase)
    return {"state": row.close_reason or "open", "language": "cpp",
            "started_at": row.started_at, "deadline_at": row.deadline_at, "closed_at": row.closed_at}
