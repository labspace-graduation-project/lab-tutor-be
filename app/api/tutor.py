from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.auth import AuthSettings, CurrentUser, Database, require_frontend_origin, require_regular_practice
from app.api.catalog import CatalogId
from app.integrations import qwen_tutor
from app.repositories import catalog, judging, tutor


router = APIRouter(tags=["Tutor"])
MAX_HINT_BODY = 32_768
MAX_EDITOR_CHARS = 3800
AI_HINT_UNAVAILABLE = "AI hint unavailable. Please try again."
VISIBLE_VERDICTS = {"accepted", "wrong_answer", "time_limit", "compile_error", "runtime_error"}
FALLBACK_HINTS = {
    1: "ลองไล่ตัวอย่างที่เปิดเผยด้วยมือ แล้วจดว่าข้อมูลนำเข้าให้อะไรมา และผลลัพธ์ต้องมีอะไรบ้าง",
    2: "แบ่งวิธีคิดของคุณเป็นขั้นตอน แต่ละขั้นต้องจำข้อมูลอะไร และข้อมูลนั้นควรเปลี่ยนเมื่อไร",
    3: "ลองใช้วิธีของคุณกับข้อมูลนำเข้าที่เล็กที่สุดที่โจทย์อนุญาต แล้วลองกับตัวอย่างอื่น หาขั้นแรกที่ค่าไม่ตรงกับที่คุณไล่ด้วยมือ",
}


class HintSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: int = Field(strict=True, ge=1, le=3)
    language: Literal["c", "cpp"] | None = None
    source_code: str | None = Field(default=None, min_length=1, max_length=MAX_EDITOR_CHARS, repr=False)
    attempt_id: UUID | None = None
    request_id: UUID | None = None  # Client-generated key; a retry with the same key reuses the saved reply.


class HintResponse(BaseModel):
    problem_id: int
    level: int
    hint: str
    source: Literal["authored", "fallback", "qwen"]
    quota_remaining: int | None = None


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
        raise HTTPException(status_code=422, detail="Invalid hint level, editor code, or attempt ID") from None


@router.get("/tutor/capabilities")
def tutor_capabilities(settings: AuthSettings) -> dict[str, bool | list[str]]:
    return {
        "code_help_languages": ["cpp"] if settings.code_help_go else [],
        "qwen_cpp_pilot": settings.qwen_cpp_pilot and not settings.practice_loop,
        "chat": settings.tutor_chat,
        "practice": settings.practice_loop,
    }


def public_feedback(rows: list[dict]) -> list[dict]:
    feedback = []
    stdout_budget = 320
    for row in rows:
        if not isinstance(row, dict):
            continue
        example = row.get("example")
        status = row.get("status")
        if type(example) is not int or not 1 <= example <= judging.MAX_CASES:
            continue
        if not isinstance(status, str) or status not in VISIBLE_VERDICTS:
            continue
        entry = {"visible_example": example, "status": status}
        stdout = row.get("stdout")
        if isinstance(stdout, str) and stdout and status == "wrong_answer" and stdout_budget:
            excerpt = stdout[:min(160, stdout_budget)]
            entry["stdout_excerpt"] = excerpt
            stdout_budget -= len(excerpt)
        feedback.append(entry)
    return feedback


def prepared_hint(db: Database, problem_id: int, level: int) -> tuple[str, str]:
    authored = tutor.authored_hint(db, problem_id, level)
    return (authored, "authored") if authored else (FALLBACK_HINTS[level], "fallback")


@router.get("/problems/{problem_id}/hints", response_model_exclude_none=True)
def hint_history(problem_id: CatalogId, user: CurrentUser, db: Database, response: Response, settings: AuthSettings) -> list[HintResponse]:
    if catalog.get_problem(db, problem_id) is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    require_regular_practice(db, user.id)
    rows = tutor.history(db, user.id, problem_id)
    remaining = None if settings.practice_loop else tutor.quota_left(tutor.last_slot(db, user.id, problem_id))
    hints = []
    for row in rows:
        level = row.level
        if settings.practice_loop:
            hint = row.reply if row.reply_source == "authored" else tutor.authored_hint(db, problem_id, level)
            if hint:
                hints.append(HintResponse(problem_id=problem_id, level=level, hint=hint, source="authored"))
            continue
        hint, source = (row.reply, row.reply_source) if row.reply else prepared_hint(db, problem_id, level)
        hints.append(HintResponse(
            problem_id=problem_id, level=level, hint=hint, source=source, quota_remaining=remaining,
        ))
    response.headers["Cache-Control"] = "no-store"
    return hints


@router.post(
    "/problems/{problem_id}/hints",
    response_model_exclude_none=True,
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
    settings: AuthSettings,
) -> HintResponse:
    result = catalog.get_problem(db, problem_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    require_regular_practice(db, user.id)
    if settings.practice_loop:
        if selection.language is None or selection.source_code is not None or selection.attempt_id is not None:
            raise HTTPException(422, "Choose a language and level without editor context")
        hint = tutor.authored_hint(db, problem_id, selection.level)
        if not hint:
            raise HTTPException(404, "Prepared hint unavailable")
        if selection.level > tutor.highest_level(db, user.id, problem_id) + 1:
            raise HTTPException(409, "Request hint levels in order")
        try:
            _, saved_hint, saved_source = tutor.record_request(
                db, user.id, problem_id, selection.level,
                request_id=selection.request_id or uuid4(), reply=hint, reply_source="authored",
            )
            if saved_source != "authored":
                raise tutor.RequestKeyConflict
            hint = saved_hint
        except tutor.RequestKeyConflict:
            raise HTTPException(409, "Request ID already used") from None
        except tutor.HintLimitExceeded:
            raise HTTPException(429, "Hint request limit reached", headers={"Retry-After": "60"}) from None
        db.commit()
        response.headers["Cache-Control"] = "no-store"
        return HintResponse(problem_id=problem_id, level=selection.level, hint=hint, source="authored")
    if settings.qwen_cpp_pilot and selection.language is None:
        raise HTTPException(status_code=422, detail="Select C or C++ for a hint")

    use_qwen = settings.qwen_cpp_pilot and selection.language == "cpp"
    if not use_qwen and (selection.source_code is not None or selection.attempt_id is not None):
        raise HTTPException(
            status_code=503 if selection.language == "cpp" else 422,
            detail=AI_HINT_UNAVAILABLE if selection.language == "cpp" else "Editor context is only accepted for C++",
        )

    level = selection.level
    user_id = user.id
    charged = False
    try:
        if use_qwen:
            code = selection.source_code
            if not code or not code.strip() or "\x00" in code:
                raise HTTPException(status_code=422, detail="Enter C++ code before requesting a hint")
            if selection.request_id is not None:
                saved = tutor.saved_reply(db, user_id, selection.request_id, problem_id, level)
                if saved is not None:
                    response.headers["Cache-Control"] = "no-store"
                    return HintResponse(
                        problem_id=problem_id, level=level, hint=saved.reply, source=saved.reply_source,
                        quota_remaining=tutor.quota_left(saved.quota_slot),
                    )
        if level > tutor.highest_level(db, user_id, problem_id) + 1:
            raise HTTPException(status_code=409, detail="Request hint levels in order")
        if use_qwen:
            tutor.check_request_limit(db, user_id)
            tutor.next_quota_slot(db, user_id, problem_id)
            problem, _ = result
            rows = []
            if selection.attempt_id is not None:
                rows = judging.tutor_visible_feedback(db, selection.attempt_id, user_id, problem_id, code)
            feedback = public_feedback(rows)
            try:
                context = qwen_tutor.hint_context(level, problem.statement, code, feedback)
                db.rollback()  # Release the read transaction during inference.
                hint, source = qwen_tutor.generate_hint(level, context, code, feedback), "qwen"
                charged = True
            except qwen_tutor.AiHintUnavailable:
                # A failed model reply must not block the next level, so serve the prepared hint for free.
                hint, source = prepared_hint(db, problem_id, level)
        else:
            hint, source = prepared_hint(db, problem_id, level)
        quota_remaining, hint, source = tutor.record_request(
            db, user_id, problem_id, level, code_hint=charged,
            # Save every AI reply for history, and a fallback under the client key so a retry matches.
            request_id=selection.request_id or uuid4() if charged else selection.request_id if use_qwen else None,
            reply=hint, reply_source=source,
        )
    except tutor.HintLimitExceeded:
        raise HTTPException(status_code=429, detail="Hint request limit reached", headers={"Retry-After": "60"}) from None
    except tutor.RequestKeyConflict:
        raise HTTPException(status_code=409, detail="request_id was already used for a different hint") from None
    except tutor.HintQuotaExceeded:
        raise HTTPException(status_code=429, detail="AI hint quota exhausted for this problem") from None

    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return HintResponse(
        problem_id=problem_id,
        level=level,
        hint=hint,
        source=source,
        quota_remaining=quota_remaining,
    )
