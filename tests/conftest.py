import os
import subprocess
import time
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe

import pytest

PORT = 55432
PASSWORD = "test-only"
ORIGIN = "http://localhost:3000"
# Point TEST_DATABASE_URL at a throwaway PostgreSQL to skip Docker. The suite truncates its tables.
DATABASE_URL = os.environ.get("TEST_DATABASE_URL") or f"postgresql+psycopg://lab_tutor:{PASSWORD}@127.0.0.1:{PORT}/lab_tutor"

# Set before app modules import so cached settings point at the throwaway database, not .env.
os.environ.update(
    DATABASE_URL=DATABASE_URL,
    FRONTEND_ORIGIN=ORIGIN,
    SESSION_COOKIE_SECURE="false",
    JUDGE0_DEMO_ONLY="false",
    JUDGE0_TEAM_EMAILS="",
    EMBEDDED_WORKER="false",
    TUTOR_CHAT="false",
    CODE_HELP_GO="false",
    QWEN_CPP_PILOT="false",
    PRACTICE_LOOP="false",
    GOOGLE_CLIENT_ID="test-client",
    SMTP_HOST="smtp.invalid",
    SMTP_FROM="noreply@example.com",
    JUDGE0_BASE_URL="https://judge0.invalid",
    JUDGE0_AUTH_MODE="judge0",
    JUDGE0_C_LANGUAGE_ID="103",
    JUDGE0_CPP_LANGUAGE_ID="105",
)


def _migrate():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(scope="session")
def database():
    if os.environ.get("TEST_DATABASE_URL"):
        _migrate()
        yield
        return
    run = subprocess.run(
        ["docker", "run", "-d", "--rm", "-p", f"127.0.0.1:{PORT}:5432",
         "-e", "POSTGRES_DB=lab_tutor", "-e", "POSTGRES_USER=lab_tutor",
         "-e", f"POSTGRES_PASSWORD={PASSWORD}", "postgres:18"],
        capture_output=True, text=True,
    )
    if run.returncode != 0:
        pytest.skip(f"Docker unavailable: {run.stderr.strip()}")
    container = run.stdout.strip()
    try:
        # The image restarts Postgres after init, so require a real query rather than pg_isready.
        for _ in range(60):
            ready = subprocess.run(
                ["docker", "exec", container, "psql", "-h", "127.0.0.1", "-U", "lab_tutor", "-c", "select 1"],
                capture_output=True,
            )
            if ready.returncode == 0:
                break
            time.sleep(1)
        else:
            pytest.fail("Postgres did not become ready")
        _migrate()
        yield
    finally:
        subprocess.run(["docker", "stop", container], capture_output=True)


@pytest.fixture
def db(database):
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from app.db.session import get_engine

    with Session(get_engine()) as session:
        yield session
    with get_engine().begin() as conn:
        # Keep the seeded DSA subject row; the catalog import expects it.
        conn.execute(text(
            "TRUNCATE hint_requests, email_auth_tokens, login_rate_counters, judging_attempts, hidden_tests, visible_examples, problem_hints, "
            "learning_unit_revisions, learning_unit_skills, learning_path_steps, learning_units, "
            "learning_paths, skills, problems, topics, courses, "
            "browser_sessions, users RESTART IDENTITY CASCADE"
        ))
        conn.execute(text("UPDATE subjects SET published_at = NULL"))


@pytest.fixture
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, headers={"Origin": ORIGIN}) as c:
        yield c


@pytest.fixture
def make_problem(db):
    """Create a published legacy problem and mirror it into the platform catalog like the seeder does."""
    from sqlalchemy import text

    from app.models.catalog import Course, Problem, Topic, VisibleExample
    from app.models.judging import HiddenTest

    def make(title: str = "Sum") -> int:
        course = db.query(Course).first() or Course(title="DSA", description="d", published=True)
        db.add(course)
        db.flush()
        topic = db.query(Topic).first() or Topic(course_id=course.id, name="Arrays")
        db.add(topic)
        db.flush()
        problem = Problem(
            course_id=course.id, topic_id=topic.id, title=title, statement="s", constraints="c",
            difficulty="easy", starter_code_c="c", starter_code_cpp="cpp", published=True,
        )
        db.add(problem)
        db.flush()
        db.add(VisibleExample(problem_id=problem.id, position=1, input="1 2", expected_output="3"))
        db.add(HiddenTest(problem_id=problem.id, position=1, input="SECRET-IN", expected_output="SECRET-OUT"))
        db.flush()  # raw SQL does not autoflush, and the import copies these rows
        db.execute(text("SELECT platform_import_missing_dsa_catalog()"))
        db.commit()
        return problem.id

    return make


@pytest.fixture
def problem_id(make_problem):
    return make_problem()


@pytest.fixture
def make_user(db):
    """Create a user with a live session and return the raw session cookie value."""
    from app.models.auth import BrowserSession, User

    def make(name: str) -> str:
        user = User(google_subject=f"g-{name}", email=f"{name}@example.com", display_name=name)
        db.add(user)
        db.flush()
        token = token_urlsafe(32)
        db.add(BrowserSession(
            user_id=user.id, token_hash=sha256(token.encode()).hexdigest(),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
        db.commit()
        return token

    return make


@pytest.fixture
def import_catalog(db):
    """Publish legacy rows into the v2 catalog the way the migration function does."""
    from sqlalchemy import text

    def run():
        db.execute(text("SELECT platform_import_missing_dsa_catalog()"))
        db.commit()

    return run
