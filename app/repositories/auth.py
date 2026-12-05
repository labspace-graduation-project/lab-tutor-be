from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.auth import BrowserSession, User


def upsert_active_user(
    db: Session, subject: str, email: str, display_name: str | None
) -> User | None:
    new_user = insert(User).values(google_subject=subject, email=email, display_name=display_name)
    return db.scalar(
        new_user.on_conflict_do_update(
            index_elements=[User.google_subject],
            set_={"email": new_user.excluded.email, "display_name": new_user.excluded.display_name},
            where=User.active.is_(True),
        ).returning(User)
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
