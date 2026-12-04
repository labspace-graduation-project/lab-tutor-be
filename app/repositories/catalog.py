from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Course, Problem, Topic, VisibleExample


def list_courses(db: Session, limit: int, offset: int):
    return db.scalars(
        select(Course)
        .where(Course.published.is_(True))
        .order_by(Course.position, Course.id)
        .limit(limit)
        .offset(offset)
    ).all()


def published_course_exists(db: Session, course_id: int) -> bool:
    return db.scalar(
        select(Course.id).where(Course.id == course_id, Course.published.is_(True))
    ) is not None


def published_problems():
    return (
        select(Problem, Topic.name.label("topic"))
        .join(Course, Course.id == Problem.course_id)
        .join(Topic, (Topic.id == Problem.topic_id) & (Topic.course_id == Problem.course_id))
        .where(Problem.published.is_(True), Course.published.is_(True))
    )


def list_problems(db: Session, course_id: int, limit: int, offset: int):
    return db.execute(
        published_problems()
        .where(Problem.course_id == course_id)
        .order_by(Problem.position, Problem.id)
        .limit(limit)
        .offset(offset)
    ).all()


def get_problem(db: Session, problem_id: int):
    return db.execute(published_problems().where(Problem.id == problem_id)).one_or_none()


def list_visible_examples(db: Session, problem_id: int):
    return db.scalars(
        select(VisibleExample)
        .where(VisibleExample.problem_id == problem_id)
        .order_by(VisibleExample.position)
    ).all()
