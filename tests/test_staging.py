from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.integrations.judge0 import Judge0, JudgeResult
from app.main import app
from app.staging import neon_url


def test_neon_direct_connection():
    raw = "postgresql://user:p%40ss@ep-demo.ap-southeast-1.aws.neon.tech/demo?sslmode=require&channel_binding=require"
    url = make_url(neon_url(raw))
    assert url.drivername == "postgresql+psycopg"
    assert url.password == "p@ss" and url.query["channel_binding"] == "require"
    for bad in ("", raw.replace("ep-demo", "ep-demo-pooler"), raw.replace("require", "disable"),
                raw.replace("neon.tech", "example.org"), raw + "&host=localhost"):
        with pytest.raises(ValueError):
            neon_url(bad)


def test_demo_scope_checks_api_and_already_queued_work(client, db, make_user, problem_id, monkeypatch):
    from app.models.auth import User
    from app.repositories import judging
    from app.worker import take_work

    token = make_user("regular")
    user = db.query(User).one()
    attempt = judging.enqueue(db, user.id, problem_id, "run", "c", "synthetic")
    db.commit()
    monkeypatch.setattr(get_settings(), "judge0_demo_only", True)
    client.cookies.set("lab_tutor_session", token)
    body = {"language": "c", "problem_id": problem_id, "source_code": "synthetic"}
    for path in ("runs", "submissions"):
        assert client.post("/api/v1/" + path, json=body).status_code == 403
    assert take_work() is None
    db.refresh(attempt)
    assert attempt.status == "judging_error" and attempt.source_code is None
    monkeypatch.setattr(get_settings(), "judge0_team_emails", "other@example.com, Regular@Example.com")
    assert client.post("/api/v1/runs", json=body).status_code == 202
    assert take_work().source == "synthetic"
    user.email = "demo@lab-tutor.invalid"
    db.commit()
    assert client.post("/api/v1/runs", json=body).status_code == 202
    assert take_work().source == "synthetic"


def test_embedded_worker_drains_on_start_and_enqueue(db, make_user, problem_id, monkeypatch):
    from app.repositories import judging
    from app.models.auth import User

    token = make_user("stage")
    uid = db.query(User).one().id
    queued = judging.enqueue(db, uid, problem_id, "run", "c", "synthetic")
    path = f"/api/v1/submissions/{queued.id}"
    db.commit()
    calls = []

    def fake(self, language, source, stdin, deadline, want_messages=True):
        calls.append(stdin)
        return JudgeResult("accepted", b"3")

    monkeypatch.setattr(Judge0, "run_case", fake)
    monkeypatch.setattr(get_settings(), "embedded_worker", True)
    with TestClient(app, headers={"Origin": get_settings().frontend_origin}) as client:
        client.cookies.set("lab_tutor_session", token)

        def check(location):
            deadline = monotonic() + 10
            while monotonic() < deadline:
                if client.get(location).json()["status"] == "accepted":
                    return
                sleep(0.05)
            pytest.fail("Worker did not complete queued attempt")

        check(path)
        result = client.post("/api/v1/runs", json={
            "language": "c", "problem_id": problem_id, "source_code": "synthetic",
        })
        assert result.status_code == 202
        check(result.headers["Location"])
        assert calls == ["1 2", "1 2"]
