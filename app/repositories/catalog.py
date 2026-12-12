from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import Course, Problem, Topic
from app.repositories import platform_catalog


# Run, submit, hint and recommendation paths share the public catalog's
# publication rule, so a withdrawn lab is unavailable everywhere at once.
def published_course_exists(db: Session, course_id: int) -> bool:
    return platform_catalog.published_course_exists(db, course_id)


def published_problems():
    return (
        select(Problem, Topic.name.label("topic"))
        .join(Course, Course.id == Problem.course_id)
        .join(Topic, (Topic.id == Problem.topic_id) & (Topic.course_id == Problem.course_id))
        .where(Problem.id.in_(platform_catalog.PUBLISHED_PROBLEM_IDS))
    )


def get_problem(db: Session, problem_id: int):
    return db.execute(published_problems().where(Problem.id == problem_id)).one_or_none()
