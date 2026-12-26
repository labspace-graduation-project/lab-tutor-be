import re
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from hmac import compare_digest
from ipaddress import ip_address
from secrets import token_urlsafe
from typing import Annotated, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.login_limit import retry_after
from app.db.session import get_db
from app.integrations.google import (
    GoogleIdentity,
    GoogleVerificationUnavailable,
    InvalidGoogleCredential,
    verify_google_credential,
)
from app.models.auth import User
from app.repositories import auth, study


router = APIRouter(tags=["Auth"])
Database = Annotated[Session, Depends(get_db)]
AuthSettings = Annotated[Settings, Depends(get_settings)]
COOKIE_NAME = "lab_tutor_session"
COOKIE_PATH = "/api/v1"
SESSION_LIFETIME = timedelta(hours=12)
MAX_LOGIN_BODY = 16_384
SESSION_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
AuthBody = TypeVar("AuthBody", bound=BaseModel)
GoogleCredential = Annotated[str, Field(
    max_length=12_288, pattern=r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$",
)]


class GoogleLogin(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    credential: GoogleCredential = Field(repr=False)


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str | None
    display_name: str | None
    username: str | None
    google_linked: bool


def require_frontend_origin(request: Request, settings: AuthSettings) -> None:
    if request.headers.get("origin") != settings.frontend_origin:
        raise HTTPException(status_code=403, detail="Origin not allowed")


def client_address(request: Request, settings: Settings) -> str:
    # The frontend proxy hides the student's address. Believe its header only with the shared secret.
    secret = settings.proxy_secret
    if secret and compare_digest(request.headers.get("x-proxy-secret", "").encode(), secret.get_secret_value().encode()):
        try:
            return str(ip_address(request.headers.get("x-client-ip", "")))
        except ValueError:
            pass
    return request.client.host if request.client else "unknown"


def limit_auth_request(request: Request, db: Database, settings: AuthSettings) -> None:
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise HTTPException(status_code=415, detail="Expected application/json")

    wait = retry_after(db, client_address(request, settings))
    if wait is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many authentication requests",
            headers={"Retry-After": str(wait)},
        )


def auth_body(model: type[AuthBody]):
    async def read_body(
        request: Request, _rate_limit: Annotated[None, Depends(limit_auth_request)]
    ) -> AuthBody:
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_LOGIN_BODY:
                raise HTTPException(status_code=413, detail="Authentication request too large")
            body.extend(chunk)
        try:
            return model.model_validate_json(body)
        except ValidationError:
            raise HTTPException(status_code=422, detail="Invalid authentication request") from None

    return read_body


def auth_request_schema(model: type[BaseModel]) -> dict:
    return {"requestBody": {"required": True, "content": {"application/json": {"schema": model.model_json_schema()}}}}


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


def require_regular_practice(db: Session, uid: int):
    if get_settings().study_versions:
        # Serialize admission with study start, finish and withdrawal in other tabs.
        study.lock_participant(db, uid)
        if study.in_timed_session(db, uid):
            raise HTTPException(423, "Regular practice unavailable during a study session")


def verify_google(credential: str, settings: Settings) -> GoogleIdentity:
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google sign-in is not configured")

    try:
        return verify_google_credential(credential, settings.google_client_id)
    except InvalidGoogleCredential:
        raise HTTPException(status_code=401, detail="Invalid Google credential") from None
    except GoogleVerificationUnavailable:
        raise HTTPException(status_code=503, detail="Google sign-in temporarily unavailable") from None


def start_session(request: Request, response: Response, settings: Settings, db: Session, user: User) -> Profile:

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


@router.post(
    "/auth/google",
    response_model=Profile,
    dependencies=[Depends(require_frontend_origin)],
    openapi_extra=auth_request_schema(GoogleLogin),
)
def google_login(
    request: Request,
    response: Response,
    login: Annotated[GoogleLogin, Depends(auth_body(GoogleLogin))],
    settings: AuthSettings,
    db: Database,
) -> Profile:
    identity = verify_google(login.credential, settings)
    user = auth.upsert_active_user(db, identity.subject, identity.email, identity.display_name)
    if user is None:
        raise HTTPException(status_code=403, detail="Account unavailable")
    return start_session(request, response, settings, db, user)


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
