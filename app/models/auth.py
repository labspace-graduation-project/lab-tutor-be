from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, RecordTimestampsMixin


class User(RecordTimestampsMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("username", name="uq_users_username"),
        CheckConstraint("google_subject IS NOT NULL OR username IS NOT NULL", name="ck_users_has_sign_in_method"),
        CheckConstraint("(username IS NULL) = (password_hash IS NULL)", name="ck_users_password_credentials_pair"),
        CheckConstraint("username ~ '^[a-z0-9_]{3,32}$'", name="ck_users_username_format"),
        CheckConstraint("email_verified_at IS NULL OR email IS NOT NULL", name="ck_users_verified_email_present"),
        CheckConstraint("password_hash IS NULL OR email_verified_at IS NOT NULL", name="ck_users_password_recovery_verified"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    google_subject: Mapped[str | None] = mapped_column(String(255), unique=True)
    username: Mapped[str | None] = mapped_column(String(32))
    password_hash: Mapped[str | None] = mapped_column(Text, deferred=True)
    email: Mapped[str | None] = mapped_column(String(254))
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    display_name: Mapped[str | None] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(server_default=true())

    @property
    def google_linked(self) -> bool:
        return self.google_subject is not None


class BrowserSession(CreatedAtMixin, Base):
    __tablename__ = "browser_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class LoginRateCounter(Base):
    __tablename__ = "login_rate_counters"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int]


class EmailAuthToken(CreatedAtMixin, Base):
    __tablename__ = "email_auth_tokens"
    __table_args__ = (
        CheckConstraint("purpose IN ('verify_email', 'reset_password')", name="ck_email_auth_tokens_purpose"),
        CheckConstraint("purpose <> 'reset_password' OR user_id IS NOT NULL", name="ck_email_auth_tokens_reset_owner"),
    )

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    email: Mapped[str] = mapped_column(String(254), index=True)
    purpose: Mapped[str] = mapped_column(String(20))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
