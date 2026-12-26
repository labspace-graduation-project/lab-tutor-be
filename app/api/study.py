"""Synthetic study rehearsal only. No provider dispatch or private task content."""
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import text

from app.api.auth import AuthSettings, CurrentUser, Database, auth_request_schema, require_frontend_origin
from app.repositories import study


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


def read_consent(model):
    async def read(request: Request):
        if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise HTTPException(415, "Expected application/json")
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > 1024:
                raise HTTPException(413, "Consent request too large")
            data.extend(chunk)
        try:
            return model.model_validate_json(data)
        except ValidationError:
            raise HTTPException(422, "Invalid consent request") from None

    return read


def summary(db, uid, settings):
    records = study.history(db, uid)
    versions = settings.study_rehearsal.versions if settings.study_rehearsal else {}
    allowed = (settings.practice_loop and study.eligible(records, versions)
               and study.session(db, uid, "initial") is not None)
    return {"versions": versions, "providers": [], "pilot_allowed": allowed,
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
        study.invalidate(db, uid)
    result = summary(db, uid, settings)
    db.commit()
    return result


def session_result(db, uid, settings, phase, action):
    if not settings.study_rehearsal or not settings.practice_loop:
        raise HTTPException(404, "Study unavailable")
    study.lock_participant(db, uid)
    if not summary(db, uid, settings)["pilot_allowed"]:
        raise HTTPException(403, "Study access denied")
    result = study.transition(db, uid, phase, action, settings.study_rehearsal.minutes)
    if result is None:
        raise HTTPException(404, "Session not found")
    db.commit()
    if action != "status" and result["state"] in ("locked", "missed", "ready"):
        raise HTTPException(409, "Session unavailable")
    return result


@router.get("/study/{phase}")
def status(phase: Phase, db: Database, user: CurrentUser, settings: AuthSettings):
    return session_result(db, user.id, settings, phase, "status")


@router.post("/study/{phase}/{action}", dependencies=writes)
def change_session(phase: Phase, action: Literal["start", "finish"], db: Database,
                   user: CurrentUser, settings: AuthSettings):
    return session_result(db, user.id, settings, phase, action)
