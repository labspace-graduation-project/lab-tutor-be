from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories import platform_catalog as catalog


router = APIRouter(tags=["Catalog"])
Database = Annotated[Session, Depends(get_db)]
CatalogId = Annotated[int, Path(ge=1, le=2_147_483_647)]
PageSize = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0, le=10_000)]


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str


class ProblemSummary(BaseModel):
    id: int
    course_id: int
    title: str
    topic: str
    difficulty: Literal["easy", "medium", "hard"]


class StarterCode(BaseModel):
    language: Literal["c", "cpp"]
    code: str


class ExampleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    input: str
    expected_output: str


class ProblemDetail(ProblemSummary):
    statement: str
    constraints: str
    starter_code: list[StarterCode]
    visible_examples: list[ExampleResponse]


@router.get("/courses", response_model=list[CourseResponse])
def list_courses(db: Database, limit: PageSize = 25, offset: PageOffset = 0):
    return catalog.list_courses(db, limit, offset)


@router.get("/courses/{course_id}/problems", response_model=list[ProblemSummary])
def list_problems(course_id: CatalogId, db: Database, limit: PageSize = 25, offset: PageOffset = 0):
    if not catalog.published_course_exists(db, course_id):
        raise HTTPException(status_code=404, detail="Course not found")
    return catalog.list_problems(db, course_id, limit, offset)


@router.get("/problems/{problem_id}", response_model=ProblemDetail)
def get_problem(problem_id: CatalogId, db: Database):
    result = catalog.get_problem(db, problem_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    return result
