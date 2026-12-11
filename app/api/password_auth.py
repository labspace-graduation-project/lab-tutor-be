from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import (
    AuthSettings, CurrentUser, Database, GoogleCredential, GoogleLogin, Profile, auth_body, auth_request_schema,
    require_frontend_origin, start_session, verify_google,
)
from app.core.config import Settings
from app.integrations.recovery_email import EmailDeliveryUnavailable, send_password_reset, send_verification
from app.models.auth import EmailAuthToken, User
from app.repositories import auth


router = APIRouter(prefix="/auth", tags=["Auth"], dependencies=[Depends(require_frontend_origin)])
hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)
GOOGLE_FRESHNESS_SECONDS = 300
VerificationCode = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]


class RecoveryEmail(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    email: EmailStr = Field(max_length=254)


class PasswordLogin(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,32}$")
    password: str = Field(min_length=15, max_length=128, repr=False)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.lower()


class ForgotPassword(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,32}$")

    @field_validator("username")
    @classmethod
    def normalize_username(cls, value: str) -> str:
        return value.lower()


class ResetPassword(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    token: VerificationCode = Field(repr=False)
    password: str = Field(min_length=15, max_length=128, repr=False)


class Register(PasswordLogin):
    email_token: VerificationCode = Field(repr=False)


class PasswordSetup(Register):
    credential: GoogleCredential = Field(repr=False)


@lru_cache
def dummy_password_hash() -> str:
    return hasher.hash(token_urlsafe(32))


def token_digest(value: str) -> str:
    return sha256(value.encode("ascii")).hexdigest()


def send_email_code(db: Session, settings: Settings, email: str, user_id: int | None) -> Response:
    if not settings.smtp_host or not settings.smtp_from:
        raise HTTPException(status_code=503, detail="Verification email is not configured")
    code = token_urlsafe(32)
    if not auth.start_email_verification(db, email, token_digest(code), user_id):
        raise HTTPException(
            status_code=429, detail="Wait before requesting another code",
            headers={"Retry-After": str(auth.EMAIL_COOLDOWN_SECONDS)},
        )
    db.commit()
    try:
        send_verification(settings, email, code)
    except EmailDeliveryUnavailable:
        raise HTTPException(status_code=503, detail="Verification email temporarily unavailable") from None
    return Response(status_code=202, headers={"Cache-Control": "no-store"})


def verified_email(db: Session, token: str, user_id: int | None) -> EmailAuthToken:
    verification = auth.lock_email_verification(db, token_digest(token), user_id)
    if verification is None:
        raise HTTPException(status_code=422, detail="Invalid or expired email verification code")
    return verification


def require_google_setup(user: User) -> str:
    if user.google_subject is None:
        raise HTTPException(status_code=403, detail="Google sign-in required")
    if user.username is not None:
        raise HTTPException(status_code=409, detail="Password sign-in is already enabled")
    return user.google_subject


@router.post("/register/email", status_code=202, openapi_extra=auth_request_schema(RecoveryEmail))
def register_email(
    body: Annotated[RecoveryEmail, Depends(auth_body(RecoveryEmail))], settings: AuthSettings, db: Database
) -> Response:
    return send_email_code(db, settings, body.email, None)


@router.post("/register", status_code=201, response_model=Profile, openapi_extra=auth_request_schema(Register))
def register(
    request: Request, response: Response, body: Annotated[Register, Depends(auth_body(Register))],
    settings: AuthSettings, db: Database,
) -> Profile:
    verification = verified_email(db, body.email_token, None)
    password_hash = hasher.hash(body.password)
    now = datetime.now(timezone.utc)
    user = auth.insert_password_user(db, body.username, password_hash, verification.email, now)
    if user is None:
        raise HTTPException(status_code=409, detail="Username unavailable")
    verification.consumed_at = now
    return start_session(request, response, settings, db, user)


@router.post("/login", response_model=Profile, openapi_extra=auth_request_schema(PasswordLogin))
def login(
    request: Request, response: Response, body: Annotated[PasswordLogin, Depends(auth_body(PasswordLogin))],
    settings: AuthSettings, db: Database,
) -> Profile:
    user = db.scalar(select(User).where(User.username == body.username, User.active.is_(True)))
    password_hash = user.password_hash if user else None
    try:
        hasher.verify(password_hash or dummy_password_hash(), body.password)
    except (VerificationError, InvalidHashError):
        raise HTTPException(status_code=401, detail="Invalid username or password") from None
    if user is None or password_hash is None:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    if hasher.check_needs_rehash(password_hash):
        user.password_hash = hasher.hash(body.password)
    return start_session(request, response, settings, db, user)


@router.post("/password/setup/email", status_code=202, openapi_extra=auth_request_schema(RecoveryEmail))
def setup_email(
    body: Annotated[RecoveryEmail, Depends(auth_body(RecoveryEmail))],
    user: CurrentUser, settings: AuthSettings, db: Database,
) -> Response:
    require_google_setup(user)
    return send_email_code(db, settings, body.email, user.id)


@router.post("/password/setup", response_model=Profile, openapi_extra=auth_request_schema(PasswordSetup))
def setup(
    request: Request, response: Response, body: Annotated[PasswordSetup, Depends(auth_body(PasswordSetup))],
    user: CurrentUser, settings: AuthSettings, db: Database,
) -> Profile:
    subject = require_google_setup(user)
    identity = verify_google(body.credential, settings)
    token_age = datetime.now(timezone.utc).timestamp() - identity.issued_at
    if identity.subject != subject or not 0 <= token_age <= GOOGLE_FRESHNESS_SECONDS:
        raise HTTPException(status_code=401, detail="Confirm the signed-in Google account again")

    verification = verified_email(db, body.email_token, user.id)
    user = db.scalar(
        select(User).where(User.id == user.id, User.active.is_(True))
        .with_for_update().execution_options(populate_existing=True)
    )
    if user is None or require_google_setup(user) != subject:
        raise HTTPException(status_code=403, detail="Account unavailable")

    now = datetime.now(timezone.utc)
    user.username = body.username
    user.password_hash = hasher.hash(body.password)
    user.email = verification.email
    user.email_verified_at = now
    verification.consumed_at = now
    try:
        db.flush()
    except IntegrityError as exc:
        if getattr(getattr(exc.orig, "diag", None), "constraint_name", None) != "uq_users_username":
            raise
        db.rollback()
        raise HTTPException(status_code=409, detail="Username unavailable") from None
    return start_session(request, response, settings, db, user)


def deliver_reset(settings: Settings, email: str, token: str) -> None:
    try:
        send_password_reset(settings, email, token)
    except EmailDeliveryUnavailable:
        pass  # The response must not reveal whether the account exists or delivery failed.


@router.post("/password/forgot", status_code=202, openapi_extra=auth_request_schema(ForgotPassword))
def forgot_password(
    body: Annotated[ForgotPassword, Depends(auth_body(ForgotPassword))],
    response: Response, background: BackgroundTasks, settings: AuthSettings, db: Database,
) -> None:
    if not settings.smtp_host or not settings.smtp_from:
        raise HTTPException(status_code=503, detail="Password reset email is not configured")
    response.headers["Cache-Control"] = "no-store"
    user = db.scalar(select(User).where(
        User.username == body.username, User.active.is_(True),
        User.password_hash.is_not(None), User.email_verified_at.is_not(None),
    ))
    if user is None or user.email is None:
        return
    token = token_urlsafe(32)
    if auth.start_password_reset(db, user.id, user.email, token_digest(token)):
        db.commit()
        # Send after responding so timing does not reveal whether the username exists.
        background.add_task(deliver_reset, settings, user.email, token)


@router.post("/password/reset", status_code=204, openapi_extra=auth_request_schema(ResetPassword))
def reset_password(
    body: Annotated[ResetPassword, Depends(auth_body(ResetPassword))], db: Database,
) -> Response:
    invalid = HTTPException(status_code=422, detail="Invalid or expired password reset link")
    reset = auth.lock_password_reset(db, token_digest(body.token))
    if reset is None or reset.user_id is None:
        raise invalid
    user = db.scalar(
        select(User).where(User.id == reset.user_id, User.active.is_(True))
        .with_for_update().execution_options(populate_existing=True)
    )
    # The link only works while it still targets the account's current verified email.
    if (
        user is None or user.password_hash is None or user.email is None
        or user.email_verified_at is None or user.email.lower() != reset.email.lower()
    ):
        raise invalid
    auth.finish_password_reset(db, user, hasher.hash(body.password), datetime.now(timezone.utc))
    db.commit()
    return Response(status_code=204, headers={"Cache-Control": "no-store"})


@router.post("/google/link", response_model=Profile, openapi_extra=auth_request_schema(GoogleLogin))
def link_google(
    body: Annotated[GoogleLogin, Depends(auth_body(GoogleLogin))],
    response: Response, user: CurrentUser, settings: AuthSettings, db: Database,
) -> Profile:
    response.headers["Cache-Control"] = "no-store"
    if user.google_subject is not None:
        raise HTTPException(status_code=409, detail="A Google account is already linked")
    identity = verify_google(body.credential, settings)
    if not 0 <= datetime.now(timezone.utc).timestamp() - identity.issued_at <= GOOGLE_FRESHNESS_SECONDS:
        raise HTTPException(status_code=401, detail="Confirm the Google account again")

    user = db.scalar(
        select(User).where(User.id == user.id, User.active.is_(True))
        .with_for_update().execution_options(populate_existing=True)
    )
    if user is None:
        raise HTTPException(status_code=403, detail="Account unavailable")
    if user.google_subject is not None:
        raise HTTPException(status_code=409, detail="A Google account is already linked")
    user.google_subject = identity.subject
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That Google account belongs to another user") from None
    profile = Profile.model_validate(user)
    db.commit()
    return profile
