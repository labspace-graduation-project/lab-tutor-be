"""Start the single-instance Render staging service with a dedicated Neon database."""
import os

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session
import uvicorn

from app.core.config import get_settings
from app.db.session import get_engine
from app.seed_first_lab import seed_first_lab


def neon_url(raw: str) -> str:
    try:
        url = make_url(raw)
    except ArgumentError:
        raise ValueError("Invalid staging database URL") from None
    host = url.host or ""
    if (url.drivername not in {"postgresql", "postgresql+psycopg"}
            or not host.endswith(".neon.tech") or "-pooler." in host
            or not url.database or not url.password or not url.username
            or set(url.query) - {"sslmode", "channel_binding"}
            or url.query.get("sslmode") not in {"require", "verify-full"}):
        raise ValueError("Use the direct Neon connection string with TLS")
    return url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


def main():
    os.environ["DATABASE_URL"] = neon_url(os.environ.get("DATABASE_URL", ""))
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.session_cookie_secure:
        raise RuntimeError("Staging requires secure cookies")
    command.upgrade(Config("alembic.ini"), "head")
    if os.environ.get("STAGING_SEED_ARRAYS") == "true":
        with Session(get_engine()) as db, db.begin():
            seed_first_lab(db)
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")),
                workers=1, access_log=False)


if __name__ == "__main__":
    main()
