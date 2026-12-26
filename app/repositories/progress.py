from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.catalog import Course, Problem, Topic
from app.models.judging import Attempt
from app.models.tutor import HintRequest
from app.repositories import platform_catalog
from app.repositories.judging import REGULAR_PRACTICE


PRACTICE_FAILURES = ("wrong_answer", "time_limit", "compile_error", "runtime_error")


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
    return db.execute(
        select(
            Attempt.id, Attempt.problem_id, Attempt.kind, Attempt.language,
            Attempt.status, Attempt.created_at, Attempt.deadline_at,
        )
        .where(Attempt.user_id == user_id, REGULAR_PRACTICE)
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()


def problem_activity(db: Session, user_id: int, course_id: int | None) -> list[ProblemActivity]:
    submissions = (
        select(
            Attempt.problem_id,
            func.count().label("total"),
            func.max(Attempt.created_at).filter(Attempt.status == "accepted").label("last_accepted"),
            func.max(Attempt.created_at).filter(Attempt.status.in_(PRACTICE_FAILURES)).label("last_failed"),
        )
        .where(Attempt.user_id == user_id, Attempt.kind == "submission", REGULAR_PRACTICE)
        .group_by(Attempt.problem_id)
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
