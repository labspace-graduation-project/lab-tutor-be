from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel

from app.api.auth import CurrentUser, Database
from app.api.catalog import PageOffset, PageSize
from app.api.judging import Status
from app.repositories import catalog, judging, progress
from app.services.progress import recommend


router = APIRouter(tags=["Progress"])
CourseQuery = Annotated[int | None, Query(ge=1, le=2_147_483_647)]


class AttemptSummary(BaseModel):
    id: UUID
    problem_id: int
    kind: Literal["run", "submission"]
    language: Literal["c", "cpp"]
    status: Status
    created_at: datetime


class TopicProgress(BaseModel):
    course_id: int
    topic_id: int
    topic: str
    total_problems: int = 0
    submissions: int = 0
    solved_problems: int = 0
    hint_requests: int = 0


class ProgressResponse(BaseModel):
    total_problems: int
    submissions: int
    solved_problem_ids: list[int]
    hint_requests: int
    topics: list[TopicProgress]


class Recommendation(BaseModel):
    problem_id: int
    course_id: int
    topic: str
    title: str
    difficulty: Literal["easy", "medium", "hard"]
    reason: str


def published_activity(db: Database, user_id: int, course_id: int | None) -> list[progress.ProblemActivity]:
    if course_id is not None and not catalog.published_course_exists(db, course_id):
        raise HTTPException(status_code=404, detail="Course not found")
    return progress.problem_activity(db, user_id, course_id)


@router.get("/me/submissions")
def list_my_attempts(
    response: Response, user: CurrentUser, db: Database, limit: PageSize = 25, offset: PageOffset = 0,
) -> list[AttemptSummary]:
    response.headers["Cache-Control"] = "no-store"
    return [
        AttemptSummary(
            id=row.id,
            problem_id=row.problem_id,
            kind=row.kind,
            language=row.language,
            status=judging.effective_status(row.status, row.deadline_at),
            created_at=row.created_at,
        )
        for row in progress.recent_attempts(db, user.id, limit, offset)
    ]


@router.get("/me/progress")
def get_my_progress(
    response: Response, user: CurrentUser, db: Database, course_id: CourseQuery = None,
) -> ProgressResponse:
    response.headers["Cache-Control"] = "no-store"
    activity = published_activity(db, user.id, course_id)
    topics: dict[int, TopicProgress] = {}
    solved_ids = []
    for problem in activity:
        topic = topics.get(problem.topic_id)
        if topic is None:
            topic = TopicProgress(course_id=problem.course_id, topic_id=problem.topic_id, topic=problem.topic)
            topics[problem.topic_id] = topic
        topic.total_problems += 1
        topic.submissions += problem.submissions
        topic.hint_requests += problem.hint_requests
        if problem.last_accepted is not None:
            topic.solved_problems += 1
            solved_ids.append(problem.problem_id)

    return ProgressResponse(
        total_problems=len(activity),
        submissions=sum(topic.submissions for topic in topics.values()),
        solved_problem_ids=solved_ids,
        hint_requests=sum(topic.hint_requests for topic in topics.values()),
        topics=list(topics.values()),
    )


@router.get("/me/recommendations")
def get_my_recommendations(
    response: Response, user: CurrentUser, db: Database, course_id: CourseQuery = None,
) -> list[Recommendation]:
    response.headers["Cache-Control"] = "no-store"
    return [
        Recommendation(
            problem_id=problem.problem_id,
            course_id=problem.course_id,
            topic=problem.topic,
            title=problem.title,
            difficulty=problem.difficulty,
            reason=reason,
        )
        for problem, reason in recommend(published_activity(db, user.id, course_id))
    ]
