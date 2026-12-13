"""Contract for POST /problems/{id}/hints (code hints) as seen by the frontend."""
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.api.tutor import HintSelection
from app.core.config import get_settings
from app.integrations import qwen_tutor
from app.main import app

COOKIE = "lab_tutor_session"
CODE = "int main() { return 0; }"
QUOTA = 10


@pytest.fixture
def pilot(monkeypatch):
    """Enable the Qwen C++ pilot with a fake model; `calls` records every model invocation."""
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(update={"qwen_cpp_pilot": True})
    calls = []

    def generate(level, context, code, feedback):
        calls.append(level)
        return f"Generated hint number {len(calls)} for level {level}."

    monkeypatch.setattr(qwen_tutor, "generate_hint", generate)
    yield calls
    app.dependency_overrides.clear()


def hint(client, token, problem_id, **extra):
    body = {"level": 1, "language": "cpp", "source_code": CODE, **extra}
    return client.post(f"/api/v1/problems/{problem_id}/hints", json=body, cookies={COOKIE: token})


def slots_used(db) -> int:
    return db.scalar(text("SELECT count(*) FROM hint_requests WHERE quota_slot IS NOT NULL"))


def test_new_hint_returns_the_reply_and_uses_one_slot(client, problem_id, make_user, pilot, db):
    res = hint(client, make_user("a"), problem_id)
    assert res.status_code == 200
    assert res.json() == {
        "problem_id": problem_id, "level": 1, "source": "qwen",
        "hint": "Generated hint number 1 for level 1.", "quota_remaining": QUOTA - 1,
    }
    assert res.headers["cache-control"] == "no-store"
    assert pilot == [1] and slots_used(db) == 1


@pytest.mark.skipif(
    "request_id" not in HintSelection.model_fields,
    reason="request_id replay is on feature/tutor-idempotent-quota and is not on develop yet",
)
def test_retry_with_same_request_id_returns_the_saved_reply_without_a_new_slot(
    client, problem_id, make_user, pilot, db,
):
    token, key = make_user("a"), str(uuid4())
    first = hint(client, token, problem_id, request_id=key)
    retry = hint(client, token, problem_id, request_id=key)
    assert first.status_code == retry.status_code == 200
    assert first.json() == retry.json()
    assert len(pilot) == 1 and slots_used(db) == 1  # the model was not called and no slot was spent


def test_provider_failure_serves_a_prepared_hint_and_uses_no_slot(client, problem_id, make_user, pilot, monkeypatch, db):
    def unavailable(*args):
        raise qwen_tutor.AiHintUnavailable

    monkeypatch.setattr(qwen_tutor, "generate_hint", unavailable)
    token = make_user("a")
    res = hint(client, token, problem_id)
    assert res.status_code == 200
    assert res.json()["source"] in {"authored", "fallback"} and "quota_remaining" not in res.json()
    assert res.headers["cache-control"] == "no-store"
    assert slots_used(db) == 0
    monkeypatch.setattr(qwen_tutor, "generate_hint", lambda *a: "Back online.")
    assert hint(client, token, problem_id).json()["quota_remaining"] == QUOTA - 1  # the failed try cost nothing


def test_exhausted_quota_returns_429_without_retry_after(client, problem_id, make_user, pilot, db):
    token = make_user("a")
    for _ in range(QUOTA):
        assert hint(client, token, problem_id).status_code == 200
        # Age the rows so the separate 8-per-minute rate limit (which does send Retry-After) is not hit.
        db.execute(text("UPDATE hint_requests SET created_at = created_at - interval '2 minutes'"))
        db.commit()
    calls_before = len(pilot)
    res = hint(client, token, problem_id)
    assert res.status_code == 429
    assert res.json() == {"detail": "AI hint quota exhausted for this problem"}
    assert "retry-after" not in res.headers  # waiting does not help; only the rate limit says to retry
    assert len(pilot) == calls_before and slots_used(db) == QUOTA
