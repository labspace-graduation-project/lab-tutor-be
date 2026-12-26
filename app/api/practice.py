from hashlib import sha256
from typing import Annotated, TypeVar
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.auth import AuthSettings, CurrentUser, Database, require_frontend_origin, require_regular_practice
from app.api.catalog import CatalogId
from app.repositories import platform_catalog, practice


class CheckAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item_id: int = Field(strict=True, ge=1, le=2_147_483_647)
    answer: str = Field(min_length=1, max_length=200)
    request_id: UUID


class LessonAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lesson_id: int = Field(strict=True, ge=1, le=2_147_483_647)
    exercise_answer: str = Field(min_length=1, max_length=200)
    request_id: UUID


def require_practice(settings: AuthSettings, response: Response):
    if not settings.practice_loop:
        raise HTTPException(404, "Practice unavailable", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(tags=["Practice"], dependencies=[Depends(require_practice)])
write_dependencies = [Depends(require_frontend_origin)]


Answer = TypeVar("Answer", CheckAnswer, LessonAnswer)


async def read_answer(request: Request, model: type[Answer]) -> Answer:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(415, "Expected application/json")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 4096:
            raise HTTPException(413, "Practice answer too large")
        data.extend(chunk)
    try:
        parsed = model.model_validate_json(data)
    except ValidationError:
        raise HTTPException(422, "Invalid practice answer") from None
    answer = parsed.answer if isinstance(parsed, CheckAnswer) else parsed.exercise_answer
    if not answer.strip() or "\x00" in answer:
        raise HTTPException(422, "Invalid practice answer")
    return parsed


async def read_check(request: Request) -> CheckAnswer:
    return await read_answer(request, CheckAnswer)


async def read_lesson(request: Request) -> LessonAnswer:
    return await read_answer(request, LessonAnswer)


def require_public_skill(db, skill_id):
    if not practice.is_public_skill(db, skill_id):
        raise HTTPException(404, "Skill not found", headers={"Cache-Control": "no-store"})


def grade(db, user, skill_id, activity, body, grade_answer, item_id, answer):
    require_public_skill(db, skill_id)
    require_regular_practice(db, user.id)
    uid, key = user.id, body.request_id
    digest = sha256(f"{activity}:{skill_id}:{item_id}:{answer}".encode()).hexdigest()
    previous = practice.activity_request(db, uid, key)
    if previous:
        if previous["body_digest"] != digest:
            raise HTTPException(409, "Request ID already used")
        return previous["result"]
    if practice.recent_count(db, uid, activity) >= 30:
        raise HTTPException(429, "Practice answer rate limit reached", headers={"Retry-After": "60"})
    result = grade_answer(db, skill_id, uid, key, item_id, answer)
    if result is None:
        raise HTTPException(404, "Practice item not found")
    practice.save_request(db, uid, key, activity, digest, result)
    db.commit()
    return result


@router.get("/courses/{course_id}/skills")
def list_skills(course_id: CatalogId, db: Database):
    if not platform_catalog.published_course_exists(db, course_id):
        raise HTTPException(404, "Course not found")
    return [dict(skill) for skill in practice.list_skills(db, course_id)]


@router.get("/skills/{skill_id}/check")
def check_items(skill_id: CatalogId, db: Database, user: CurrentUser):
    require_public_skill(db, skill_id)
    require_regular_practice(db, user.id)
    return {"items": [dict(item) for item in practice.check_items(db, skill_id)]}


@router.post("/skills/{skill_id}/check/answers", dependencies=write_dependencies, openapi_extra={
    "requestBody": {"required": True, "content": {"application/json": {"schema": CheckAnswer.model_json_schema()}}},
})
def answer_check(skill_id: CatalogId, db: Database, user: CurrentUser,
                 body: Annotated[CheckAnswer, Depends(read_check)]):
    return grade(db, user, skill_id, "check", body, practice.answer_check, body.item_id, body.answer)


@router.get("/skills/{skill_id}/lesson")
def lessons(skill_id: CatalogId, db: Database, user: CurrentUser,
            mistake: Annotated[str | None, Query(min_length=1, max_length=40)] = None):
    require_public_skill(db, skill_id)
    require_regular_practice(db, user.id)
    return {"lessons": [dict(lesson) for lesson in practice.lessons(db, skill_id, mistake)]}


@router.post("/skills/{skill_id}/lesson/complete", dependencies=write_dependencies, openapi_extra={
    "requestBody": {"required": True, "content": {"application/json": {"schema": LessonAnswer.model_json_schema()}}},
})
def complete_lesson(skill_id: CatalogId, db: Database, user: CurrentUser,
                    body: Annotated[LessonAnswer, Depends(read_lesson)]):
    return grade(db, user, skill_id, "lesson", body, practice.complete_lesson, body.lesson_id, body.exercise_answer)
