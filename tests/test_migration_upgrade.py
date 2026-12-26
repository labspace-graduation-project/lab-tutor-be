"""Upgrade a seeded V1 database to head and back (GRA-33). Uses its own database, created and dropped here."""
import os
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app.db.session import get_db, get_engine
from app.main import app
from app.seed_first_lab import seed_first_lab

V1 = "0012_hint_replies"
HISTORY = """
INSERT INTO judging_attempts (id, user_id, problem_id, kind, language, status, deadline_at, visible_results,
                              hidden_total, hidden_passed)
    VALUES (:run, :uid, :pid, 'run', 'c', 'compile_error', now(),
            '[{"example": 1, "status": "compile_error", "stdout": "", "compile_output": "main.c:1: error"}]', NULL, NULL),
           (:submission, :uid, :pid, 'submission', 'cpp', 'accepted', now(),
            '[{"example": 1, "status": "accepted", "stdout": "3"}]', 4, 4);
INSERT INTO hint_requests (user_id, problem_id, level, request_id, reply, reply_source)
    VALUES (:uid, :pid, 1, gen_random_uuid(), 'V1 hint', 'authored')
"""


@pytest.fixture
def v1_database(database):
    url = make_url(os.environ["DATABASE_URL"])
    name = f"upgrade_{uuid4().hex}"
    with get_engine().connect().execution_options(isolation_level="AUTOCOMMIT") as admin:
        admin.execute(text(f"CREATE DATABASE {name}"))
        engine = create_engine(url.set(database=name), hide_parameters=True)
        try:
            yield engine
        finally:
            engine.dispose()
            admin.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


def alembic(engine, *command):
    # A new process, because settings and the app engine are cached for the suite's own database.
    result = subprocess.run(
        [sys.executable, "-m", "alembic", *command], capture_output=True, text=True,
        env={**os.environ, "DATABASE_URL": engine.url.render_as_string(hide_password=False)},
    )
    assert result.returncode == 0, result.stderr


def tables(engine):
    with engine.connect() as db:
        return set(db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")))


def contents(engine, columns=None):
    """Every V1 row, using V1's columns so an added column is not mistaken for a changed row."""
    with engine.connect() as db:
        columns = columns or {
            table: list(db.scalars(text("""
                SELECT quote_ident(column_name) FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = :name ORDER BY ordinal_position
            """), {"name": table}))
            for table in tables(engine) - {"alembic_version"}
        }
        return columns, {
            table: sorted(map(repr, db.execute(text(f'SELECT {", ".join(names)} FROM "{table}"')).all()))
            for table, names in columns.items()
        }


def read_through_api(engine, client, token, ids):
    def use_upgraded_database():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = use_upgraded_database
    try:
        client.cookies.set("lab_tutor_session", token)
        course = client.get("/api/v1/courses").json()[0]["id"]
        problems = client.get(f"/api/v1/courses/{course}/problems").json()
        lab = client.get(f"/api/v1/problems/{ids['pid']}")
        assert len(problems) == 5 and lab.status_code == 200
        attempts = [client.get(f"/api/v1/submissions/{ids[key]}").json() for key in ("run", "submission")]
        assert [item["status"] for item in attempts] == ["compile_error", "accepted"]
        solved = client.get("/api/v1/me/progress").json()["solved_problem_ids"]
        assert solved == [ids["pid"]]
        assert client.get(f"/api/v1/problems/{ids['pid']}/hints").json()[0]["hint"] == "V1 hint"
    finally:
        del app.dependency_overrides[get_db]


def test_seeded_v1_survives_upgrade_downgrade_and_reupgrade(v1_database, client):
    from datetime import datetime, timedelta, timezone
    from hashlib import sha256
    from secrets import token_urlsafe

    from app.models.auth import BrowserSession, User

    engine, token = v1_database, token_urlsafe(32)
    alembic(engine, "upgrade", V1)
    with Session(engine) as db:
        assert seed_first_lab(db) == 5
        user = User(google_subject="g-v1", email="v1@example.com", display_name="v1")
        db.add(user)
        db.flush()
        db.add(BrowserSession(user_id=user.id, token_hash=sha256(token.encode()).hexdigest(),
                              expires_at=datetime.now(timezone.utc) + timedelta(hours=1)))
        ids = {"uid": user.id, "pid": db.scalar(text("SELECT min(id) FROM problems")),
               "run": uuid4(), "submission": uuid4()}
        for statement in HISTORY.split(";"):
            db.execute(text(statement), ids)
        db.commit()
    v1_tables = tables(engine)
    columns, before = contents(engine)
    assert before["problems"] and before["hidden_tests"] and len(before["judging_attempts"]) == 2

    alembic(engine, "upgrade", "head")
    added = tables(engine) - v1_tables
    assert {"practice_skills", "practice_consents", "practice_activity_requests"} <= added
    assert contents(engine, columns)[1] == before
    with engine.begin() as db:
        # The upgrade must not invent practice records for existing students.
        assert not [name for name in added if db.scalar(text(f'SELECT count(*) FROM "{name}"'))]
        db.execute(text("""INSERT INTO practice_skills (course_id, slug, name, position)
                           SELECT id, 'range-sum', 'Range Sum', 1 FROM courses"""))
    read_through_api(engine, client, token, ids)

    alembic(engine, "downgrade", V1)
    assert tables(engine) == v1_tables
    assert contents(engine) == (columns, before)

    alembic(engine, "upgrade", "head")
    assert contents(engine, columns)[1] == before
    with engine.connect() as db:
        assert db.scalar(text("SELECT count(*) FROM practice_skills")) == 0  # downgrade discards V2 records
    read_through_api(engine, client, token, ids)
