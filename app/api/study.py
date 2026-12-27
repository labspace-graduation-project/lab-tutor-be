"""Study rehearsal. Off by default. Study tasks and attempts are reachable only through these routes."""
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text

from app.api.auth import AuthSettings, CurrentUser, Database, auth_request_schema, require_frontend_origin
from app.api.chat import failed_example, redact
from app.api.judging import MAX_BODY_BYTES, attempt_response
from app.integrations import code_help
from app.integrations.gemini_tutor import ChatUnavailable
from app.repositories import chat, judging, study, tutor


def no_store(response: Response):
    response.headers["Cache-Control"] = "no-store"


router = APIRouter(tags=["Study"], dependencies=[Depends(no_store)])
writes = [Depends(require_frontend_origin)]
Phase = Literal["initial", "follow_up"]


class Withdrawal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: UUID


class Grant(Withdrawal):
    type: Literal["terms", "privacy", "research"]
    version: str = Field(min_length=1, max_length=64)


class StudyCode(Withdrawal):
    source_code: str = Field(min_length=1, max_length=judging.MAX_SOURCE_BYTES, repr=False)


class StudyHint(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    level: int = Field(ge=1, le=3)
    source_code: str | None = Field(default=None, max_length=6000, repr=False)


def read_consent(model, limit=1024):
    async def read(request: Request):
        if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise HTTPException(415, "Expected application/json")
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > limit:
                raise HTTPException(413, "Request too large")
            data.extend(chunk)
        try:
            return model.model_validate_json(data)
        except ValidationError:
            raise HTTPException(422, "Invalid request") from None

    return read


def summary(db, uid, settings):
    records = study.history(db, uid)
    config = settings.study_rehearsal
    versions = config.versions if config else {}
    allowed = (settings.practice_loop and study.eligible(records, versions)
               and study.session(db, uid, "initial") is not None)
    return {"versions": versions, "notices": config.notices if config else {}, "providers": [], "pilot_allowed": allowed,
            "history": [dict(record) for record in records]}


@router.get("/me/consents")
def consents(db: Database, user: CurrentUser, settings: AuthSettings):
    return summary(db, user.id, settings)


@router.post("/me/consents", dependencies=writes, openapi_extra=auth_request_schema(Grant))
def accept(db: Database, user: CurrentUser, settings: AuthSettings,
           body: Annotated[Grant, Depends(read_consent(Grant))]):
    uid = user.id
    study.lock_participant(db, uid)
    config = settings.study_rehearsal
    if not config or not study.session(db, uid, "initial"):
        raise HTTPException(403, "Study unavailable")
    if config.versions[body.type] != body.version:
        raise HTTPException(409, "Notice version changed")
    params = {"uid": uid, "kind": body.type, "version": body.version, "key": body.request_id}
    previous = db.execute(text("""
        SELECT c.consent_type, c.version FROM practice_consent_receipts r
        JOIN practice_consents c ON c.id=r.consent_id AND c.user_id=r.user_id
        WHERE r.user_id=:uid AND r.request_id=:key AND r.action='accept'
    """), params).one_or_none()
    if previous:
        if tuple(previous) != (body.type, body.version):
            raise HTTPException(409, "Request ID already used")
        return summary(db, uid, settings)
    if db.scalar(text("""
        SELECT count(*) FROM practice_consent_receipts
        WHERE user_id=:uid AND action='accept' AND created_at > statement_timestamp() - interval '1 minute'
    """), params) >= 12:
        raise HTTPException(429, "Too many grants", headers={"Retry-After": "60"})
    db.execute(text("""
        INSERT INTO practice_consents (user_id, consent_type, version, accepted_at, acceptance_request_id)
        VALUES (:uid, :kind, :version, clock_timestamp(), :key)
        ON CONFLICT (user_id, consent_type, version) WHERE withdrawn_at IS NULL DO NOTHING
    """), params)
    db.execute(text("""
        INSERT INTO practice_consent_receipts (user_id, request_id, action, consent_id)
        SELECT :uid, :key, 'accept', id FROM practice_consents
        WHERE user_id=:uid AND consent_type=:kind AND version=:version AND withdrawn_at IS NULL
    """), params)
    result = summary(db, uid, settings)
    db.commit()
    return result


@router.post("/me/consents/{grant_id}/withdraw", dependencies=writes,
             openapi_extra=auth_request_schema(Withdrawal))
def withdraw(grant_id: Annotated[int, Path(gt=0, le=2**63 - 1)], db: Database, user: CurrentUser,
             settings: AuthSettings, body: Annotated[Withdrawal, Depends(read_consent(Withdrawal))]):
    uid = user.id
    study.lock_participant(db, uid)
    params = {"uid": uid, "id": grant_id, "key": body.request_id}
    kind = db.scalar(text("SELECT consent_type FROM practice_consents WHERE user_id=:uid AND id=:id"), params)
    if kind is None:
        raise HTTPException(404, "Consent not found")
    if db.scalar(text("""
        SELECT 1 FROM practice_consent_receipts
        WHERE user_id=:uid AND request_id=:key AND action='withdraw' AND consent_id<>:id
    """), params):
        raise HTTPException(409, "Request ID already used")
    db.execute(text("""
        UPDATE practice_consents SET withdrawn_at=clock_timestamp(), withdrawal_request_id=:key
        WHERE id=:id AND user_id=:uid AND withdrawn_at IS NULL
    """), params)
    db.execute(text("""
        INSERT INTO practice_consent_receipts (user_id, request_id, action, consent_id)
        VALUES (:uid, :key, 'withdraw', :id) ON CONFLICT DO NOTHING
    """), params)
    if kind != "ai_training":  # not required for the study
        study.erase(db, uid)
    result = summary(db, uid, settings)
    db.commit()
    return result


def enter(db, uid, settings):
    """Lock the participant and recheck consent. Every study read and write starts here."""
    if not settings.study_rehearsal or not settings.practice_loop:
        raise HTTPException(404, "Study unavailable")
    study.lock_participant(db, uid)
    if not summary(db, uid, settings)["pilot_allowed"]:
        raise HTTPException(403, "Study access denied")


def open_now(db, uid, phase):
    now = db.scalar(text("SELECT clock_timestamp()"))
    return now if study.is_open(study.session(db, uid, phase), now) else None


def session_result(db, uid, settings, phase, action):
    enter(db, uid, settings)
    if action == "start" and study.session(db, uid, phase) and study.task(db, uid, phase) is None:
        raise HTTPException(404, "Task unavailable")  # never spend the one-time timer on nothing
    result = study.transition(db, uid, phase, action, settings.study_rehearsal.minutes)
    if result is None:
        raise HTTPException(404, "Session not found")
    db.commit()
    if action != "status" and result["state"] in ("locked", "missed", "ready"):
        raise HTTPException(409, "Session unavailable")
    if "started_at" in result:
        result.update(submissions_left=study.submissions_left(db, uid, phase),
                      latest=study.latest_attempts(db, uid, phase),
                      code_help=settings.code_help_go and phase == "initial")
    return result


def study_attempt_response(db, uid, attempt_id, phase):
    result = attempt_response(db.get(judging.Attempt, attempt_id)).model_dump(exclude={"problem_id", "diagnostics"})
    # The follow-up measures work without help, so labels from either session are withheld while it is open.
    if not open_now(db, uid, "follow_up"):
        done = result["kind"] == "submission" and result["status"] not in judging.ACTIVE_STATUSES
        result["misconceptions"] = study.misconceptions(db, attempt_id) if done else []
    saved = study.hints(db, attempt_id) if phase == "initial" and open_now(db, uid, phase) else None
    result["hints"] = saved.steps[:saved.revealed] if saved else []
    return {**result, "phase": phase, "submissions_left": study.submissions_left(db, uid, phase)}


@router.get("/study/{phase}/task")
def read_task(phase: Phase, db: Database, user: CurrentUser, settings: AuthSettings):
    enter(db, user.id, settings)
    if not open_now(db, user.id, phase):
        raise HTTPException(409, "Session unavailable")
    task = study.task(db, user.id, phase)
    if task is None:
        raise HTTPException(404, "Task unavailable")
    examples = judging.load_visible_cases(db, task.id)
    return {"title": task.title, "statement": task.statement, "constraints": task.constraints, "language": "cpp",
            "starter_code": task.starter_code_cpp,
            "visible_examples": [{"input": row.input, "expected_output": row.expected_output} for row in examples]}


def judge_code(db, user, settings, phase, kind, body):
    if "\x00" in body.source_code or not body.source_code.strip():
        raise HTTPException(422, "Invalid source code")
    try:
        source = body.source_code.encode("utf-8")
        settings.judge_language_ids()
    except UnicodeError:
        raise HTTPException(422, "Invalid source code") from None
    except ValueError:
        raise HTTPException(503, "Judging is not configured") from None
    if len(source) > judging.MAX_SOURCE_BYTES:
        raise HTTPException(422, "Invalid source code")
    uid = user.id
    enter(db, uid, settings)
    digest = sha256(f"{phase}:{kind}:".encode() + source).hexdigest()
    saved = study.attempt(db, uid, request_id=body.request_id)
    if saved:  # A retry never takes another slot, even after the session closed.
        if saved.request_digest != digest:
            raise HTTPException(409, "Request ID already used")
        return read_result(db, uid, settings, saved)
    if settings.public_judge0:
        raise HTTPException(503, "Private judging is unavailable")
    if not settings.may_judge(user.email):
        raise HTTPException(403, "Judging is limited to team and demo accounts")
    now = open_now(db, uid, phase)
    if not now:
        raise HTTPException(409, "Session unavailable")
    task = study.task(db, uid, phase)
    if task is None:
        raise HTTPException(404, "Task unavailable")
    study.expire(db, uid)
    if kind == "submission" and not study.submissions_left(db, uid, phase):
        raise HTTPException(409, "No submissions left")
    try:
        attempt = judging.enqueue(db, uid, task.id, kind, "cpp", body.source_code,
                                  track_tutor_feedback=settings.code_help_go and (phase, kind) == ("initial", "submission"))
    except judging.QueueLimitExceeded:
        raise HTTPException(429, "Judging queue limit reached", headers={"Retry-After": "60"}) from None
    study.link_attempt(db, attempt.id, uid, phase, settings.study_versions, now, body.request_id, digest)
    result = study_attempt_response(db, uid, attempt.id, phase)
    db.commit()
    if settings.embedded_worker:
        from app.worker import wake
        wake.set()
    return result


def read_result(db, uid, settings, link):
    # Stops the attempt for good if its notices are no longer the current ones.
    allowed = study.may_judge(db, link.attempt_id, settings.study_versions)
    result = study_attempt_response(db, uid, link.attempt_id, link.phase) if allowed else None
    db.commit()
    if not allowed:
        raise HTTPException(403, "Study access denied")
    return result


code_options = dict(status_code=202, dependencies=writes, openapi_extra=auth_request_schema(StudyCode))
Code = Annotated[StudyCode, Depends(read_consent(StudyCode, MAX_BODY_BYTES))]


@router.post("/study/{phase}/runs", **code_options)
def run_study(phase: Phase, db: Database, user: CurrentUser, settings: AuthSettings, body: Code):
    return judge_code(db, user, settings, phase, "run", body)


@router.post("/study/{phase}/submissions", **code_options)
def submit_study(phase: Phase, db: Database, user: CurrentUser, settings: AuthSettings, body: Code):
    return judge_code(db, user, settings, phase, "submission", body)


@router.get("/study/attempts/{attempt_id}")
def study_result(attempt_id: UUID, db: Database, user: CurrentUser, settings: AuthSettings):
    uid = user.id
    enter(db, uid, settings)
    link = study.attempt(db, uid, attempt_id=attempt_id)
    if link is None:
        raise HTTPException(404, "Attempt not found")
    return read_result(db, uid, settings, link)


@router.post("/study/attempts/{attempt_id}/hints", dependencies=writes, openapi_extra=auth_request_schema(StudyHint))
def study_hint(attempt_id: UUID, db: Database, user: CurrentUser, settings: AuthSettings,
               body: Annotated[StudyHint, Depends(read_consent(StudyHint, MAX_BODY_BYTES))]):
    uid = user.id
    if not settings.code_help_go:
        raise HTTPException(404, "Code help unavailable")

    def saved_hints():
        """Recheck consent, ownership and the open initial session. Used again after the model answers."""
        enter(db, uid, settings)
        link = study.attempt(db, uid, attempt_id=attempt_id)
        if link is None or link.phase != "initial":
            raise HTTPException(404, "Attempt not found")
        if not study.may_judge(db, attempt_id, settings.study_versions):
            db.commit()
            raise HTTPException(403, "Study access denied")
        if not open_now(db, uid, "initial"):
            raise HTTPException(409, "Session unavailable")
        return study.hints(db, attempt_id)

    saved = saved_hints()
    if body.level > (saved.revealed if saved else 0) + 1:
        raise HTTPException(409, "Request hint levels in order")
    if saved is None:
        steps = new_steps(db, user, settings, attempt_id, body.source_code)
        if saved_hints() is None:
            study.save_hints(db, attempt_id, steps, settings.code_help_selection)
    study.reveal_hint(db, attempt_id, body.level)
    saved = study.hints(db, attempt_id)
    db.commit()
    return {"hints": saved.steps[:saved.revealed]}


def new_steps(db, user, settings, attempt_id, source):
    """Ask the model for one line, as regular code help does. No transaction is open during the call."""
    task = study.task(db, user.id, "initial")
    if task is None:
        raise HTTPException(404, "Task unavailable")
    try:
        attempt = source and judging.code_help_submission(db, attempt_id, user.id, task.id, source, study=True)
    except UnicodeError:
        raise HTTPException(422, "Invalid source code") from None
    example = failed_example(attempt, [{"input": row.input} for row in judging.load_visible_cases(db, task.id)])
    lines = code_help.prepare(source)
    if not lines:
        raise HTTPException(422, "C++ submission is unsupported for AI code help")
    lines = [(number, redact(line, user.display_name)) for number, line in lines]
    payload = {"statement": task.statement, "input": example, "lines": [line for _, line in lines]}
    try:
        chat.lock(db)
        chat.count_call(db, user.id)
        db.commit()
        line = code_help.select_line(payload, settings)
        if line is None:
            raise ChatUnavailable
        return code_help.build_steps(lines, line - 1)
    except tutor.HintLimitExceeded:
        raise HTTPException(429, "Chat rate limit reached", headers={"Retry-After": "60"}) from None
    except code_help.TooLong:
        raise HTTPException(422, "C++ submission is too long for AI code help") from None
    except ChatUnavailable:
        raise HTTPException(503, "Code help unavailable. Try again.") from None


@router.get("/study/{phase}")
def status(phase: Phase, db: Database, user: CurrentUser, settings: AuthSettings):
    return session_result(db, user.id, settings, phase, "status")


@router.post("/study/{phase}/{action}", dependencies=writes)
def change_session(phase: Phase, action: Literal["start", "finish"], db: Database,
                   user: CurrentUser, settings: AuthSettings):
    return session_result(db, user.id, settings, phase, action)
