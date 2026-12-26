from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID, uuid4

from sqlalchemy import func, select, text, true, update
from sqlalchemy.orm import Session, defer

from app.models.catalog import VisibleExample
from app.models.judging import Attempt, HiddenTest


ACTIVE_STATUSES = ("queued", "running")
QUEUE_TTL = timedelta(minutes=10)
WORKER_LEASE = timedelta(minutes=2)
TUTOR_FEEDBACK_TTL = timedelta(minutes=30)
MAX_CASES = 20
# Keeps study attempts out of public polling, history, progress and regular tutor feedback.
# A study route must check consent itself.
REGULAR_PRACTICE = text("NOT EXISTS (SELECT 1 FROM practice_study_attempts WHERE attempt_id = judging_attempts.id)")
MAX_CASE_BYTES = 64 * 1024
MAX_SOURCE_BYTES = 32 * 1024


class QueueLimitExceeded(Exception):
    pass


def effective_status(status: str, deadline_at: datetime) -> str:
    if status in ACTIVE_STATUSES and deadline_at <= datetime.now(timezone.utc):
        return "judging_error"
    return status


def enqueue(
    db: Session, user_id: int, problem_id: int, kind: str, language: str, source_code: str,
    *, track_tutor_feedback: bool = False,
) -> Attempt:
    # Serialize the count-and-insert so concurrent API processes share the same limits.
    db.execute(text("SELECT pg_advisory_xact_lock(429541301)"))
    now = datetime.now(timezone.utc)
    recent = Attempt.created_at >= now - timedelta(minutes=1)
    active = Attempt.status.in_(ACTIVE_STATUSES) & (Attempt.deadline_at > now)
    owner = Attempt.user_id == user_id
    total_recent, total_active, own_recent, own_active = db.execute(
        select(
            func.count().filter(recent),
            func.count().filter(active),
            func.count().filter(recent, owner),
            func.count().filter(active, owner),
        ).where(recent | active)
    ).one()
    if total_recent >= 30 or total_active >= 40 or own_recent >= 6 or own_active >= 3:
        raise QueueLimitExceeded

    attempt = Attempt(
        id=uuid4(),
        user_id=user_id,
        problem_id=problem_id,
        kind=kind,
        language=language,
        source_code=source_code,
        tutor_source_digest=sha256(source_code.encode("utf-8")).hexdigest() if track_tutor_feedback else None,
        status="queued",
        deadline_at=now + QUEUE_TTL,
    )
    db.add(attempt)
    db.flush()
    return attempt


def get_owned_attempt(db: Session, attempt_id: UUID, user_id: int) -> Attempt | None:
    return db.scalar(
        select(Attempt)
        .options(defer(Attempt.source_code, raiseload=True))
        .where(Attempt.id == attempt_id, Attempt.user_id == user_id, REGULAR_PRACTICE)
    )


def tutor_visible_feedback(
    db: Session, attempt_id: UUID, user_id: int, problem_id: int, source_code: str, language: str = "cpp"
) -> list[dict]:
    return db.scalar(
        select(Attempt.visible_results).where(
            Attempt.id == attempt_id,
            Attempt.user_id == user_id,
            Attempt.problem_id == problem_id,
            Attempt.language == language,
            Attempt.status.not_in(ACTIVE_STATUSES),
            Attempt.created_at > func.statement_timestamp() - TUTOR_FEEDBACK_TTL,
            Attempt.tutor_source_digest == sha256(source_code.encode("utf-8")).hexdigest(),
            REGULAR_PRACTICE,
        )
    ) or []


def code_help_submission(db, attempt_id, uid, pid, source, *, study=False):
    """Only the study route, which has checked consent, may ask for a study attempt."""
    return db.execute(select(Attempt.id, Attempt.user_id, Attempt.problem_id, Attempt.status,
                             Attempt.visible_results).where(
        Attempt.id == attempt_id, Attempt.user_id == uid, Attempt.problem_id == pid,
        Attempt.kind == "submission", Attempt.language == "cpp",
        Attempt.status.not_in((*ACTIVE_STATUSES, "judging_error")),
        Attempt.created_at > func.statement_timestamp() - TUTOR_FEEDBACK_TTL,
        Attempt.tutor_source_digest == sha256(source.encode()).hexdigest(),
        true() if study else REGULAR_PRACTICE,
    )).one_or_none()


def expire_attempts(db: Session) -> None:
    db.execute(
        update(Attempt)
        .where(Attempt.status.in_(ACTIVE_STATUSES), Attempt.deadline_at <= func.now())
        .values(status="judging_error", source_code=None)
    )
    db.execute(
        update(Attempt)
        .where(
            Attempt.tutor_source_digest.is_not(None),
            Attempt.created_at <= func.statement_timestamp() - TUTOR_FEEDBACK_TTL,
        )
        .values(tutor_source_digest=None)
    )


def claim_next(db: Session) -> Attempt | None:
    attempt = db.scalar(
        select(Attempt)
        .where(Attempt.status == "queued", Attempt.deadline_at > func.now())
        .order_by(Attempt.created_at, Attempt.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if attempt is not None:
        attempt.status = "running"
        attempt.deadline_at = datetime.now(timezone.utc) + WORKER_LEASE
    return attempt


def load_visible_cases(db: Session, problem_id: int):
    return db.execute(
        select(VisibleExample.input, VisibleExample.expected_output)
        .where(VisibleExample.problem_id == problem_id)
        .order_by(VisibleExample.position)
        .limit(MAX_CASES + 1)
    ).all()


def load_hidden_cases(db: Session, problem_id: int):
    return db.execute(
        select(HiddenTest.input, HiddenTest.expected_output)
        .where(HiddenTest.problem_id == problem_id)
        .order_by(HiddenTest.position)
        .limit(MAX_CASES + 1)
    ).all()


def marked_cases(db: Session, problem_id: int, practice: bool):
    rows = db.execute(text("""
        SELECT h.input, h.expected_output, p.mistake_type_id, p.output, h.id
        FROM hidden_tests h
        LEFT JOIN practice_diagnostic_patterns p ON p.hidden_test_id = h.id
        WHERE h.problem_id = :pid AND (:practice OR p.mistake_type_id IS NULL)
        ORDER BY h.position
    """), {"pid": problem_id, "practice": practice})
    cases = []
    patterns = {}
    last_id = None
    for row in rows:
        if row.id != last_id:
            cases.append((row.input, row.expected_output))
            last_id = row.id
            if len(cases) > MAX_CASES:
                break
        if row.mistake_type_id is not None:
            patterns.setdefault(len(cases) - 1, {})[row.mistake_type_id] = row.output
    return cases, patterns


def detected_labels(db: Session, attempt: Attempt):
    return db.execute(text("""
        SELECT m.skill_id, m.code, m.label,
               EXISTS (SELECT 1 FROM practice_lessons WHERE mistake_type_id = m.id) AS lesson_available
        FROM practice_mistake_detections d JOIN practice_mistake_types m ON m.id = d.mistake_type_id
        JOIN practice_skill_problems lab ON lab.skill_id = m.skill_id AND lab.role = 'lab'
        WHERE d.attempt_id = :aid AND d.user_id = :uid AND d.state = 'detected'
          AND lab.problem_id = :pid
        ORDER BY m.priority
    """), {"aid": attempt.id, "uid": attempt.user_id, "pid": attempt.problem_id}).mappings().all()


def finish_attempt(
    db: Session,
    attempt_id: UUID,
    status: str,
    visible_results: list[dict],
    hidden_total: int | None,
    hidden_passed: int | None,
    diagnoses: dict[int, str] | None = None,
) -> None:
    owner = db.scalar(
        update(Attempt)
        .where(Attempt.id == attempt_id, Attempt.status == "running", Attempt.deadline_at > func.clock_timestamp())
        .values(
            status=status,
            visible_results=visible_results,
            hidden_total=hidden_total,
            hidden_passed=hidden_passed,
        ).returning(Attempt.user_id)
    )
    if owner is not None and diagnoses:
        db.execute(text("""
            INSERT INTO practice_mistake_detections(attempt_id, mistake_type_id, user_id, state)
            VALUES (:aid, :mid, :uid, :state)
        """), [{"aid": attempt_id, "uid": owner, "mid": mid, "state": state}
               for mid, state in diagnoses.items()])
