from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.auth import CurrentUser, Database, require_frontend_origin, require_regular_practice
from app.core.config import get_settings
from app.integrations.judge0 import Verdict
from app.models.auth import User
from app.models.judging import Attempt
from app.repositories import catalog, judging


router = APIRouter(tags=["Judging"])
MAX_BODY_BYTES = 200 * 1024
Status = Verdict | Literal["queued", "running"]


class CodeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    problem_id: int = Field(strict=True, ge=1, le=2_147_483_647)
    language: Literal["c", "cpp"]
    source_code: str = Field(min_length=1, max_length=judging.MAX_SOURCE_BYTES)


class VisibleResult(BaseModel):
    example: int
    status: Verdict
    stdout: str


class HiddenSummary(BaseModel):
    passed: int
    total: int


class AttemptResponse(BaseModel):
    id: UUID
    problem_id: int
    kind: Literal["run", "submission"]
    language: Literal["c", "cpp"]
    status: Status
    visible_results: list[VisibleResult]
    hidden_summary: HiddenSummary | None = None
    compile_output: str | None = None
    diagnostics: list[dict] = Field(default_factory=list)


async def read_code(request: Request) -> CodeRequest:
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(status_code=415, detail="Expected application/json")

    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BODY_BYTES:
            raise HTTPException(status_code=413, detail="Request too large")
        body.extend(chunk)
    try:
        payload = CodeRequest.model_validate_json(body)
        source_size = len(payload.source_code.encode("utf-8"))
    except (ValidationError, UnicodeError):
        raise HTTPException(status_code=422, detail="Invalid judging request") from None
    if source_size > judging.MAX_SOURCE_BYTES or "\x00" in payload.source_code or not payload.source_code.strip():
        raise HTTPException(status_code=422, detail="Invalid source code")
    return payload


def attempt_response(attempt: Attempt) -> AttemptResponse:
    status = judging.effective_status(attempt.status, attempt.deadline_at)
    hidden = None
    if attempt.kind == "submission" and attempt.hidden_total is not None and attempt.hidden_passed is not None:
        hidden = HiddenSummary(total=attempt.hidden_total, passed=attempt.hidden_passed)
    return AttemptResponse(
        id=attempt.id,
        problem_id=attempt.problem_id,
        kind=attempt.kind,
        language=attempt.language,
        status=status,
        visible_results=[VisibleResult.model_validate(row) for row in attempt.visible_results or []],
        hidden_summary=hidden,
        compile_output=next((row["compile_output"] for row in attempt.visible_results or [] if "compile_output" in row), None),
    )


def submit_attempt(
    db: Database, user: User, payload: CodeRequest, kind: Literal["run", "submission"], response: Response
) -> AttemptResponse:
    try:
        settings = get_settings()
        settings.judge_language_ids()
    except ValueError:
        raise HTTPException(status_code=503, detail="Judging is not configured") from None
    if not settings.may_judge(user.email):
        raise HTTPException(status_code=403, detail="Judging is limited to team and demo accounts")
    if catalog.get_problem(db, payload.problem_id) is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    require_regular_practice(db, user.id)
    try:
        attempt = judging.enqueue(
            db, user.id, payload.problem_id, kind, payload.language, payload.source_code,
            track_tutor_feedback=settings.tutor_chat or (
                payload.language == "cpp" and (settings.qwen_cpp_pilot or (settings.code_help_go and kind == "submission"))
            ),
        )
    except judging.QueueLimitExceeded:
        raise HTTPException(status_code=429, detail="Judging queue limit reached", headers={"Retry-After": "60"}) from None
    public_result = attempt_response(attempt)
    db.commit()
    if settings.embedded_worker:
        from app.worker import wake
        wake.set()
    response.headers["Cache-Control"] = "no-store"
    response.headers["Location"] = f"/api/v1/submissions/{public_result.id}"
    return public_result


RequestCode = Annotated[CodeRequest, Depends(read_code)]
CODE_REQUEST_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/json": {"schema": CodeRequest.model_json_schema()}},
    }
}


@router.post(
    "/runs", status_code=202, dependencies=[Depends(require_frontend_origin)], openapi_extra=CODE_REQUEST_BODY
)
def run_examples(response: Response, user: CurrentUser, payload: RequestCode, db: Database) -> AttemptResponse:
    return submit_attempt(db, user, payload, "run", response)


@router.post(
    "/submissions", status_code=202, dependencies=[Depends(require_frontend_origin)], openapi_extra=CODE_REQUEST_BODY
)
def submit(response: Response, user: CurrentUser, payload: RequestCode, db: Database) -> AttemptResponse:
    return submit_attempt(db, user, payload, "submission", response)


@router.get("/submissions/{attempt_id}")
def get_attempt(attempt_id: UUID, response: Response, user: CurrentUser, db: Database) -> AttemptResponse:
    response.headers["Cache-Control"] = "no-store"
    attempt = judging.get_owned_attempt(db, attempt_id, user.id)
    if attempt is None:
        raise HTTPException(status_code=404, detail="Attempt not found")
    require_regular_practice(db, user.id)
    result = attempt_response(attempt)
    if get_settings().practice_loop and attempt.kind == "submission" and result.status not in judging.ACTIVE_STATUSES:
        result.diagnostics = [dict(row) for row in judging.detected_labels(db, attempt)]
    return result
