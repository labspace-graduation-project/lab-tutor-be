import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.repositories.platform_catalog import REVISION_NO


ACTIVE_STATES = ("queued", "running")
QUEUE_TTL = timedelta(minutes=10)
WORKER_LEASE = timedelta(minutes=2)
TUTOR_FEEDBACK_TTL = timedelta(minutes=30)
MAX_CASES = 20
MAX_CASE_BYTES = 64 * 1024

# The public status keeps the pre-v2 vocabulary: a failed attempt (infrastructure) and an
# expired one read as judging_error, and a completed one reports its verdict code.
STATUS_SQL = """
    CASE WHEN a.state IN ('queued', 'running')
             THEN CASE WHEN a.deadline_at <= now() THEN 'judging_error' ELSE a.state::text END
         WHEN a.state = 'failed' THEN 'judging_error'
         ELSE COALESCE(a.public_feedback ->> 'outcome_code', 'judging_error') END
"""


class QueueLimitExceeded(Exception):
    pass


@dataclass(frozen=True)
class AttemptView:
    id: UUID
    problem_id: int
    kind: str
    language: str
    status: str
    visible_results: list
    hidden_total: int | None
    hidden_passed: int | None


@dataclass(frozen=True)
class Work:
    id: UUID
    problem_id: int
    revision_no: int
    kind: str
    language: str
    source: str


def effective_status(status: str, deadline_at: datetime) -> str:
    if status in ACTIVE_STATES and deadline_at <= datetime.now(timezone.utc):
        return "judging_error"
    return status


def enqueue(
    db: Session, user_id: int, problem_id: int, kind: str, language: str, source_code: str,
    *, track_tutor_feedback: bool = False,
) -> AttemptView:
    # Serialize the count-and-insert so concurrent API processes share the same limits.
    db.execute(text("SELECT pg_advisory_xact_lock(429541301)"))
    total_recent, total_active, own_recent, own_active = db.execute(text("""
        SELECT count(*) FILTER (WHERE created_at >= now() - interval '1 minute'),
               count(*) FILTER (WHERE state IN ('queued', 'running') AND deadline_at > now()),
               count(*) FILTER (WHERE created_at >= now() - interval '1 minute' AND user_id = :user_id),
               count(*) FILTER (WHERE state IN ('queued', 'running') AND deadline_at > now() AND user_id = :user_id)
        FROM practice_attempts
        WHERE created_at >= now() - interval '1 minute'
           OR (state IN ('queued', 'running') AND deadline_at > now())
    """), {"user_id": user_id}).one()
    if total_recent >= 30 or total_active >= 40 or own_recent >= 6 or own_active >= 3:
        raise QueueLimitExceeded

    attempt_id = uuid4()
    digest = sha256(source_code.encode("utf-8")).hexdigest() if track_tutor_feedback else None
    # The attempt ID doubles as the retry key, so the client contract needs no new field.
    db.execute(text("""
        INSERT INTO practice_attempts (
            id, user_id, unit_id, revision_no, client_request_id, mode, runtime_key,
            submission_payload, source_sha256, state, deadline_at
        ) VALUES (
            :id, :user_id, :unit_id, :revision_no, :id, CAST(:mode AS attempt_mode), :language,
            CAST(:payload AS jsonb), :digest, 'queued', now() + :ttl
        )
    """), {
        "id": attempt_id, "user_id": user_id, "unit_id": problem_id, "revision_no": REVISION_NO,
        "mode": kind, "language": language, "digest": digest, "ttl": QUEUE_TTL,
        "payload": json.dumps({"source_code": source_code}),
    })
    db.execute(text(
        "INSERT INTO learner_unit_progress (user_id, unit_id) VALUES (:user_id, :unit_id) "
        "ON CONFLICT (user_id, unit_id) DO NOTHING"
    ), {"user_id": user_id, "unit_id": problem_id})
    return AttemptView(attempt_id, problem_id, kind, language, "queued", [], None, None)


def get_owned_attempt(db: Session, attempt_id: UUID, user_id: int) -> AttemptView | None:
    row = db.execute(text(f"""
        SELECT a.id, a.unit_id AS problem_id, a.mode::text AS kind, a.runtime_key AS language,
               {STATUS_SQL} AS status,
               COALESCE(a.public_feedback -> 'visible_results', '[]'::jsonb) AS visible_results,
               r.hidden_total, r.hidden_passed
        FROM practice_attempts a
        LEFT JOIN LATERAL (
            SELECT sum(hidden_total)::int AS hidden_total, sum(hidden_passed)::int AS hidden_passed
            FROM attempt_check_results WHERE attempt_id = a.id AND mode = 'submission'
        ) r ON true
        WHERE a.id = :id AND a.user_id = :user_id
    """), {"id": attempt_id, "user_id": user_id}).mappings().one_or_none()
    return AttemptView(**row) if row else None


def tutor_visible_feedback(
    db: Session, attempt_id: UUID, user_id: int, problem_id: int, source_code: str
) -> list[dict]:
    return db.execute(text("""
        SELECT public_feedback -> 'visible_results' FROM practice_attempts
        WHERE id = :id AND user_id = :user_id AND unit_id = :unit_id AND runtime_key = 'cpp'
          AND state IN ('completed', 'failed')
          AND created_at > statement_timestamp() - :ttl
          AND source_sha256 = :digest
    """), {
        "id": attempt_id, "user_id": user_id, "unit_id": problem_id, "ttl": TUTOR_FEEDBACK_TTL,
        "digest": sha256(source_code.encode("utf-8")).hexdigest(),
    }).scalar() or []


def expire_attempts(db: Session) -> None:
    db.execute(text("""
        UPDATE practice_attempts
        SET state = 'failed', completed_at = now(), submission_payload = NULL,
            public_feedback = jsonb_build_object('outcome_code', 'judging_error', 'visible_results', '[]'::jsonb)
        WHERE state IN ('queued', 'running') AND deadline_at <= now()
    """))
    db.execute(text("""
        UPDATE practice_attempts SET source_sha256 = NULL
        WHERE source_sha256 IS NOT NULL AND created_at <= statement_timestamp() - :ttl
    """), {"ttl": TUTOR_FEEDBACK_TTL})


def claim_next(db: Session) -> Work | None:
    row = db.execute(text("""
        UPDATE practice_attempts SET state = 'running', deadline_at = now() + :lease
        WHERE id = (
            SELECT id FROM practice_attempts WHERE state = 'queued' AND deadline_at > now()
            ORDER BY created_at, id LIMIT 1 FOR UPDATE SKIP LOCKED
        )
        RETURNING id, unit_id, revision_no, mode::text AS mode, runtime_key, submission_payload ->> 'source_code' AS source
    """), {"lease": WORKER_LEASE}).one_or_none()
    if row is None:
        return None
    if row.source is None:
        finish_attempt(db, row.id, "judging_error", [], None, None)
        return None
    return Work(row.id, row.unit_id, row.revision_no, row.mode, row.runtime_key, row.source)


def _checker(db: Session, problem_id: int, revision_no: int):
    return db.execute(text("""
        SELECT c.id, c.checker_kind, c.private_config -> 'hidden_tests' AS hidden,
               r.public_content -> 'visible_examples' AS visible
        FROM activity_checkers c
        JOIN learning_unit_revisions r ON r.unit_id = c.unit_id AND r.revision_no = c.revision_no
        WHERE c.unit_id = :unit_id AND c.revision_no = :revision_no AND c.required AND c.position = 1
    """), {"unit_id": problem_id, "revision_no": revision_no}).one_or_none()


def _cases(items) -> list[tuple[str, str]]:
    cases = []
    for item in (items or [])[:MAX_CASES + 1]:
        if not isinstance(item, dict) or not isinstance(item.get("input"), str) \
                or not isinstance(item.get("expected_output"), str):
            raise ValueError("Malformed checker case")
        cases.append((item["input"], item["expected_output"]))
    return cases


def load_cases(db: Session, problem_id: int, revision_no: int, kind: str):
    """Return (visible, hidden) for a revision's code checker, or None if it cannot be judged."""
    row = _checker(db, problem_id, revision_no)
    if row is None or row.checker_kind != "code_tests":
        return None
    try:
        visible = _cases(row.visible)
        hidden = _cases(row.hidden) if kind == "submission" else []
    except ValueError:
        return None
    return visible, hidden


def finish_attempt(
    db: Session,
    attempt_id: UUID,
    status: str,
    visible_results: list[dict],
    hidden_total: int | None,
    hidden_passed: int | None,
) -> None:
    infrastructure = status == "judging_error"
    row = db.execute(text("""
        UPDATE practice_attempts
        SET state = CAST(:state AS evaluation_state),
            outcome = CAST(:outcome AS practice_outcome),
            public_feedback = jsonb_build_object(
                'outcome_code', CAST(:status AS text), 'visible_results', CAST(:visible AS jsonb)),
            submission_payload = NULL, completed_at = now()
        WHERE id = :id AND state = 'running' AND deadline_at > now()
        RETURNING user_id, unit_id, revision_no, mode::text AS mode
    """), {
        "id": attempt_id, "status": status, "state": "failed" if infrastructure else "completed",
        "outcome": None if infrastructure else ("passed" if status == "accepted" else "needs_work"),
        "visible": json.dumps(visible_results),
    }).one_or_none()
    if row is None:
        return
    checker = _checker(db, row.unit_id, row.revision_no)
    if checker is not None:
        db.execute(text("""
            INSERT INTO attempt_check_results (
                attempt_id, checker_id, unit_id, revision_no, mode, state, outcome, outcome_code,
                hidden_passed, hidden_total, public_feedback
            )
            SELECT id, :checker_id, unit_id, revision_no, mode, state, outcome, :status, :hidden_passed, :hidden_total,
                   jsonb_build_object('visible_results', public_feedback -> 'visible_results')
            FROM practice_attempts WHERE id = :id
            ON CONFLICT (attempt_id, checker_id) DO NOTHING
        """), {
            "id": attempt_id, "checker_id": checker.id, "status": status,
            "hidden_passed": hidden_passed if row.mode == "submission" else None,
            "hidden_total": hidden_total if row.mode == "submission" else None,
        })
    if status == "accepted" and row.mode == "submission":
        db.execute(text("""
            INSERT INTO learner_unit_progress (user_id, unit_id, completed_at, completion_attempt_id)
            VALUES (:user_id, :unit_id, now(), :id)
            ON CONFLICT (user_id, unit_id) DO UPDATE
            SET completed_at = COALESCE(learner_unit_progress.completed_at, EXCLUDED.completed_at),
                completion_attempt_id = COALESCE(learner_unit_progress.completion_attempt_id, EXCLUDED.completion_attempt_id)
        """), {"user_id": row.user_id, "unit_id": row.unit_id, "id": attempt_id})
