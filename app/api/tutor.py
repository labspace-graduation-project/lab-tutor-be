from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.auth import CurrentUser, Database, require_frontend_origin
from app.api.catalog import CatalogId
from app.repositories import catalog, tutor


router = APIRouter(tags=["Tutor"])
MAX_HINT_BODY = 512
FALLBACK_HINTS = {
    1: "Trace a visible example by hand. Write down what the input gives you and what the output must contain.",
    2: "Break your approach into steps. For each step, identify what information you need to track and when it should change.",
    3: "Walk your current approach through the smallest allowed input and then a different visible example. Find the first step where the state disagrees with your hand trace.",
}


class HintSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: int = Field(strict=True, ge=1, le=3)


class HintResponse(BaseModel):
    problem_id: int
    level: int
    hint: str
    source: Literal["authored", "fallback"]


async def read_hint_selection(request: Request) -> HintSelection:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Expected application/json")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_HINT_BODY:
            raise HTTPException(status_code=413, detail="Hint request too large")
        body.extend(chunk)
    try:
        return HintSelection.model_validate_json(body)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Select hint level 1, 2, or 3") from None


@router.post(
    "/problems/{problem_id}/hints",
    dependencies=[Depends(require_frontend_origin)],
    openapi_extra={"requestBody": {
        "required": True,
        "content": {"application/json": {"schema": HintSelection.model_json_schema()}},
    }},
)
def request_hint(
    problem_id: CatalogId,
    user: CurrentUser,
    selection: Annotated[HintSelection, Depends(read_hint_selection)],
    db: Database,
    response: Response,
) -> HintResponse:
    if catalog.get_problem(db, problem_id) is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    level = selection.level
    try:
        tutor.record_request(db, user.id, problem_id, level)
    except tutor.HintLimitExceeded:
        raise HTTPException(status_code=429, detail="Hint request limit reached", headers={"Retry-After": "60"}) from None

    hint = tutor.authored_hint(db, problem_id, level)
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return HintResponse(
        problem_id=problem_id,
        level=level,
        hint=hint or FALLBACK_HINTS[level],
        source="authored" if hint else "fallback",
    )
