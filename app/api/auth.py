import re
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.login_limit import retry_after
from app.db.session import get_db
from app.integrations.google import (
    GoogleVerificationUnavailable,
    InvalidGoogleCredential,
    verify_google_credential,
)
from app.models.auth import User
from app.repositories import auth


router = APIRouter(tags=["Auth"])
Database = Annotated[Session, Depends(get_db)]
AuthSettings = Annotated[Settings, Depends(get_settings)]
COOKIE_NAME = "lab_tutor_session"
COOKIE_PATH = "/api/v1"
SESSION_LIFETIME = timedelta(hours=12)
MAX_LOGIN_BODY = 16_384
SESSION_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")


class GoogleLogin(BaseModel):
    credential: str = Field(
        max_length=12_288,
        pattern=r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$",
    )


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    display_name: str | None


def require_frontend_origin(request: Request, settings: AuthSettings) -> None:
    if request.headers.get("origin") != settings.frontend_origin:
        raise HTTPException(status_code=403, detail="Origin not allowed")


def limit_google_login(request: Request, db: Database) -> None:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Expected application/json")

    client = request.client.host if request.client else "unknown"
    wait = retry_after(db, client)
    if wait is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts",
            headers={"Retry-After": str(wait)},
        )


async def read_google_login(
    request: Request, _rate_limit: Annotated[None, Depends(limit_google_login)]
) -> GoogleLogin:
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_LOGIN_BODY:
            raise HTTPException(status_code=413, detail="Sign-in request too large")
        body.extend(chunk)

    try:
        return GoogleLogin.model_validate_json(body)
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid sign-in request") from None


def cookie_token_hash(request: Request) -> str | None:
    token = request.cookies.get(COOKIE_NAME, "")
    if SESSION_TOKEN.fullmatch(token):
        return sha256(token.encode("ascii")).hexdigest()
    return None


def current_user(request: Request, db: Database) -> User:
    token_hash = cookie_token_hash(request)
    user = auth.authenticated_user(db, token_hash) if token_hash is not None else None
    if user is None:
        raise HTTPException(status_code=401, detail="Sign-in required")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


@router.post(
    "/auth/google",
    response_model=Profile,
    dependencies=[Depends(require_frontend_origin)],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": GoogleLogin.model_json_schema()}},
        }
    },
)
def google_login(
    request: Request,
    response: Response,
    login: Annotated[GoogleLogin, Depends(read_google_login)],
    settings: AuthSettings,
    db: Database,
) -> Profile:
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured")

    try:
        identity = verify_google_credential(login.credential, settings.google_client_id)
    except InvalidGoogleCredential:
        raise HTTPException(status_code=401, detail="Invalid Google credential") from None
    except GoogleVerificationUnavailable:
        raise HTTPException(status_code=503, detail="Google sign-in temporarily unavailable") from None

    user = auth.upsert_active_user(db, identity.subject, identity.email, identity.display_name)
    if user is None:
        raise HTTPException(status_code=403, detail="Account unavailable")

    previous_hash = cookie_token_hash(request)
    if previous_hash is not None:
        auth.revoke_session(db, previous_hash)

    token = token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + SESSION_LIFETIME
    auth.create_session(db, user.id, sha256(token.encode("ascii")).hexdigest(), expires_at)
    profile = Profile.model_validate(user)
    db.commit()

    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        COOKIE_NAME,
        value=token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        path=COOKIE_PATH,
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return profile


@router.get("/me", response_model=Profile)
def me(response: Response, user: CurrentUser) -> Profile:
    response.headers["Cache-Control"] = "no-store"
    return Profile.model_validate(user)


@router.post("/auth/logout", status_code=204, dependencies=[Depends(require_frontend_origin)])
def logout(request: Request, settings: AuthSettings, db: Database) -> Response:
    token_hash = cookie_token_hash(request)
    if token_hash is not None:
        auth.revoke_session(db, token_hash)
        db.commit()

    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    response.delete_cookie(
        COOKIE_NAME,
        path=COOKIE_PATH,
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    return response
