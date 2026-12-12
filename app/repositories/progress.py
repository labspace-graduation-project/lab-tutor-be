from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.catalog import Course, Problem, Topic
from app.models.practice import PracticeAttempt
from app.models.tutor import HintRequest
from app.repositories import platform_catalog
from app.repositories.judging import STATUS_SQL


@dataclass(frozen=True)
class ProblemActivity:
    problem_id: int
    course_id: int
    topic_id: int
    topic: str
    title: str
    difficulty: str
    submissions: int
    hint_requests: int
    last_accepted: datetime | None
    last_failed: datetime | None


def recent_attempts(db: Session, user_id: int, limit: int, offset: int):
    return db.execute(text(f"""
        SELECT a.id, a.unit_id AS problem_id, a.mode::text AS kind, a.runtime_key AS language,
               {STATUS_SQL} AS status, a.created_at, a.deadline_at
        FROM practice_attempts a
        WHERE a.user_id = :user_id
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT :limit OFFSET :offset
    """), {"user_id": user_id, "limit": limit, "offset": offset}).all()


def problem_activity(db: Session, user_id: int, course_id: int | None) -> list[ProblemActivity]:
    # A needs_work outcome is a student verdict; judging failures are neither a pass nor a failure.
    submissions = (
        select(
            PracticeAttempt.unit_id.label("problem_id"),
            func.count().label("total"),
            func.max(PracticeAttempt.created_at).filter(PracticeAttempt.outcome == "passed").label("last_accepted"),
            func.max(PracticeAttempt.created_at).filter(PracticeAttempt.outcome == "needs_work").label("last_failed"),
        )
        .where(PracticeAttempt.user_id == user_id, PracticeAttempt.mode == "submission")
        .group_by(PracticeAttempt.unit_id)
        .subquery()
    )
    hints = (
        select(HintRequest.problem_id, func.count().label("total"))
        .where(HintRequest.user_id == user_id)
        .group_by(HintRequest.problem_id)
        .subquery()
    )
    query = (
        select(
            Problem.id.label("problem_id"), Problem.course_id, Topic.id.label("topic_id"),
            Topic.name.label("topic"), Problem.title, Problem.difficulty,
            func.coalesce(submissions.c.total, 0).label("submissions"),
            func.coalesce(hints.c.total, 0).label("hint_requests"),
            submissions.c.last_accepted, submissions.c.last_failed,
        )
        .select_from(Problem)
        .join(Course, Course.id == Problem.course_id)
        .join(Topic, (Topic.id == Problem.topic_id) & (Topic.course_id == Problem.course_id))
        .outerjoin(submissions, submissions.c.problem_id == Problem.id)
        .outerjoin(hints, hints.c.problem_id == Problem.id)
        .where(Problem.id.in_(platform_catalog.PUBLISHED_PROBLEM_IDS))
        .order_by(Course.position, Course.id, Topic.id, Problem.position, Problem.id)
    )
    if course_id is not None:
        query = query.where(Problem.course_id == course_id)
    return [ProblemActivity(**row) for row in db.execute(query).mappings()]
