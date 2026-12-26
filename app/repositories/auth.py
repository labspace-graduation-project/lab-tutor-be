from datetime import datetime, timedelta

from sqlalchemy import case, delete, func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.auth import BrowserSession, EmailAuthToken, User


EMAIL_TOKEN_LIFETIME = timedelta(minutes=15)
EMAIL_COOLDOWN_SECONDS = 90


def upsert_active_user(
    db: Session, subject: str, email: str, display_name: str | None
) -> User | None:
    new_user = insert(User).values(google_subject=subject, email=email, display_name=display_name)
    return db.scalar(
        new_user.on_conflict_do_update(
            index_elements=[User.google_subject],
            set_={
                "email": case((User.email_verified_at.is_not(None), User.email), else_=new_user.excluded.email),
                "display_name": new_user.excluded.display_name,
            },
            where=User.active.is_(True),
        ).returning(User)
    )


def start_email_verification(db: Session, email: str, token_hash: str, user_id: int | None) -> bool:
    db.execute(text("SELECT pg_advisory_xact_lock(429541305)"))
    now = db.scalar(select(func.clock_timestamp()))
    db.execute(delete(EmailAuthToken).where(EmailAuthToken.expires_at <= now))
    cutoff = now - timedelta(seconds=EMAIL_COOLDOWN_SECONDS)
    recent = select(EmailAuthToken.token_hash).where(
        func.lower(EmailAuthToken.email) == email.lower(), EmailAuthToken.created_at > cutoff
    ).limit(1)
    if db.scalar(recent) is not None:
        return False
    db.add(EmailAuthToken(
        token_hash=token_hash, user_id=user_id, email=email, purpose="verify_email",
        created_at=now, expires_at=now + EMAIL_TOKEN_LIFETIME,
    ))
    return True


def lock_email_verification(db: Session, token_hash: str, user_id: int | None) -> EmailAuthToken | None:
    return db.scalar(
        select(EmailAuthToken).where(
            EmailAuthToken.token_hash == token_hash,
            EmailAuthToken.user_id == user_id,
            EmailAuthToken.purpose == "verify_email",
            EmailAuthToken.expires_at > func.clock_timestamp(),
            EmailAuthToken.consumed_at.is_(None),
        ).with_for_update()
    )


def insert_password_user(
    db: Session, username: str, password_hash: str, email: str, verified_at: datetime
) -> User | None:
    return db.scalar(
        insert(User).values(
            username=username, password_hash=password_hash, email=email, email_verified_at=verified_at,
        ).on_conflict_do_nothing(index_elements=[User.username]).returning(User)
    )


def create_session(db: Session, user_id: int, token_hash: str, expires_at: datetime) -> None:
    db.execute(
        delete(BrowserSession).where(
            BrowserSession.user_id == user_id, BrowserSession.expires_at <= func.now()
        )
    )
    db.add(BrowserSession(user_id=user_id, token_hash=token_hash, expires_at=expires_at))


def revoke_session(db: Session, token_hash: str) -> None:
    db.execute(delete(BrowserSession).where(BrowserSession.token_hash == token_hash))


def authenticated_user(db: Session, token_hash: str) -> User | None:
    return db.scalar(
        select(User)
        .join(BrowserSession, BrowserSession.user_id == User.id)
        .where(
            BrowserSession.token_hash == token_hash,
            BrowserSession.expires_at > func.now(),
            User.active.is_(True),
        )
    )


def start_password_reset(db: Session, user_id: int, email: str, token_hash: str) -> bool:
    db.execute(text("SELECT pg_advisory_xact_lock(429541305)"))
    # The account may have been removed or changed its email since the caller read it.
    unchanged = select(User.id).where(
        User.id == user_id, User.active.is_(True), func.lower(User.email) == email.lower()
    ).with_for_update(read=True, key_share=True)
    if db.scalar(unchanged) is None:
        return False
    now = db.scalar(select(func.clock_timestamp()))
    db.execute(delete(EmailAuthToken).where(EmailAuthToken.expires_at <= now))
    recent = select(EmailAuthToken.token_hash).where(
        EmailAuthToken.user_id == user_id,
        EmailAuthToken.purpose == "reset_password",
        EmailAuthToken.created_at > now - timedelta(seconds=EMAIL_COOLDOWN_SECONDS),
    ).limit(1)
    if db.scalar(recent) is not None:
        return False
    db.add(EmailAuthToken(
        token_hash=token_hash, user_id=user_id, email=email, purpose="reset_password",
        created_at=now, expires_at=now + EMAIL_TOKEN_LIFETIME,
    ))
    return True


def lock_password_reset(db: Session, token_hash: str) -> EmailAuthToken | None:
    return db.scalar(
        select(EmailAuthToken).where(
            EmailAuthToken.token_hash == token_hash,
            EmailAuthToken.purpose == "reset_password",
            EmailAuthToken.expires_at > func.clock_timestamp(),
            EmailAuthToken.consumed_at.is_(None),
        ).with_for_update()
    )


def finish_password_reset(db: Session, user: User, password_hash: str, now: datetime) -> None:
    user.password_hash = password_hash
    # Consume every outstanding reset link and end all browser sessions.
    db.execute(
        update(EmailAuthToken)
        .where(EmailAuthToken.user_id == user.id, EmailAuthToken.purpose == "reset_password",
               EmailAuthToken.consumed_at.is_(None))
        .values(consumed_at=now)
    )
    db.execute(delete(BrowserSession).where(BrowserSession.user_id == user.id))
