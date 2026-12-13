from uuid import uuid4

import pytest

from app.core.config import get_settings
from app.integrations import qwen_tutor
from app.main import app

COOKIE = "lab_tutor_session"
CODE = "int main() { return 0; }"


@pytest.fixture
def pilot(monkeypatch):
    """Enable the Qwen C++ pilot with a fake model; calls collects every model invocation."""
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


@pytest.mark.parametrize("slot", [7, 10])
def test_chat_slots_count_against_hints(client, problem_id, make_user, pilot, db, slot):
    from sqlalchemy import text

    token = make_user("a")
    db.execute(text("INSERT INTO code_hint_usage(user_id,unit_id,quota_slot) SELECT id,:pid,:slot FROM users"),
               {"pid": problem_id, "slot": slot})
    db.commit()
    result = hint(client, token, problem_id)
    if slot == 10:
        assert result.status_code == 429 and not pilot
    else:
        assert result.json()["quota_remaining"] == 2


def test_retry_with_same_request_id_reuses_reply_and_slot(client, problem_id, make_user, pilot):
    token, key = make_user("a"), str(uuid4())
    first = hint(client, token, problem_id, request_id=key)
    retry = hint(client, token, problem_id, request_id=key)
    assert first.status_code == retry.status_code == 200
    assert first.json() == retry.json()
    assert first.json()["quota_remaining"] == 9 and first.json()["source"] == "qwen"
    assert len(pilot) == 1  # the retry did not call the model
    nxt = hint(client, token, problem_id, request_id=str(uuid4()))
    assert nxt.json()["quota_remaining"] == 8


def test_requests_without_request_id_each_use_a_slot(client, problem_id, make_user, pilot):
    token = make_user("a")
    remaining = [hint(client, token, problem_id).json()["quota_remaining"] for _ in range(3)]
    assert remaining == [9, 8, 7]


def test_request_id_cannot_be_replayed_for_a_different_level_or_user(client, problem_id, make_user, pilot):
    a, b, key = make_user("a"), make_user("b"), str(uuid4())
    hint(client, a, problem_id, request_id=key)
    assert hint(client, a, problem_id, request_id=key, level=2).status_code == 409
    other = hint(client, b, problem_id, request_id=key)  # keys are scoped to the user
    assert other.status_code == 200 and other.json()["quota_remaining"] == 9
    assert len(pilot) == 2


def test_failed_generation_uses_no_slot_and_unlocks_the_next_level(client, problem_id, make_user, monkeypatch, pilot):
    token, key = make_user("a"), str(uuid4())

    def boom(*args):
        raise qwen_tutor.AiHintUnavailable

    monkeypatch.setattr(qwen_tutor, "generate_hint", boom)
    assert hint(client, token, problem_id).json()["source"] != "qwen"
    monkeypatch.setattr(qwen_tutor, "generate_hint", lambda *a: "A working hint after the outage.")
    ok = hint(client, token, problem_id, level=2, request_id=key)
    assert ok.status_code == 200 and ok.json()["quota_remaining"] == 9


def test_quota_is_ten_per_problem_and_exhaustion_blocks_new_keys_but_not_replays(client, problem_id, make_user, pilot, db):
    from sqlalchemy import text

    token, keys = make_user("a"), [str(uuid4()) for _ in range(10)]
    for key in keys:
        assert hint(client, token, problem_id, request_id=key).status_code == 200
        db.execute(text("UPDATE hint_requests SET created_at = created_at - interval '2 minutes'"))  # stay under 8/min
        db.commit()
    assert hint(client, token, problem_id, request_id=str(uuid4())).status_code == 429
    replay = hint(client, token, problem_id, request_id=keys[0])
    assert replay.status_code == 200 and replay.json()["quota_remaining"] == 9


def test_hint_request_id_must_be_a_uuid(client, problem_id, make_user, pilot):
    assert hint(client, make_user("a"), problem_id, request_id="not-a-uuid").status_code == 422


def test_authored_and_fallback_hints_do_not_use_quota(client, problem_id, make_user):
    token = make_user("a")
    res = client.post(f"/api/v1/problems/{problem_id}/hints", json={"level": 1}, cookies={COOKIE: token})
    assert res.status_code == 200 and res.json()["source"] == "fallback" and "quota_remaining" not in res.json()


def test_request_id_is_ignored_when_the_pilot_does_not_apply(client, problem_id, make_user, pilot):
    token, key = make_user("a"), str(uuid4())
    assert hint(client, token, problem_id, request_id=key).json()["source"] == "qwen"
    # A C hint is not a code hint, so it must never replay the saved Qwen reply.
    plain = client.post(
        f"/api/v1/problems/{problem_id}/hints",
        json={"level": 1, "language": "c", "request_id": key}, cookies={COOKIE: token},
    )
    assert plain.status_code == 200 and plain.json()["source"] == "fallback"


def history(client, token, problem_id):
    return client.get(f"/api/v1/problems/{problem_id}/hints", cookies={COOKIE: token})


def test_levels_cannot_be_skipped(client, problem_id, make_user, pilot):
    token = make_user("a")
    assert hint(client, token, problem_id, level=2).status_code == 409
    assert len(pilot) == 0  # rejected before the model runs
    assert hint(client, token, problem_id, level=1).status_code == 200
    assert hint(client, token, problem_id, level=3).status_code == 409
    assert hint(client, token, problem_id, level=2).status_code == 200


def test_history_returns_each_saved_level_to_its_owner_only(client, problem_id, make_user, pilot):
    a, b = make_user("a"), make_user("b")
    first = hint(client, a, problem_id).json()
    client.post(f"/api/v1/problems/{problem_id}/hints", json={"level": 2, "language": "c"}, cookies={COOKIE: a})
    shown = history(client, a, problem_id).json()
    assert [(item["level"], item["source"] == "qwen") for item in shown] == [(1, True), (2, False)]
    assert shown[0]["hint"] == first["hint"] and shown[0]["quota_remaining"] == 9
    assert history(client, b, problem_id).json() == []
    assert client.get(f"/api/v1/problems/{problem_id}/hints").status_code == 401


def test_retry_after_a_failed_generation_returns_the_same_fallback(client, problem_id, make_user, monkeypatch, pilot):
    token, key = make_user("a"), str(uuid4())

    def boom(*args):
        raise qwen_tutor.AiHintUnavailable

    monkeypatch.setattr(qwen_tutor, "generate_hint", boom)
    lost = hint(client, token, problem_id, request_id=key).json()
    monkeypatch.setattr(qwen_tutor, "generate_hint", lambda *a: "A working hint after the outage.")
    retry = hint(client, token, problem_id, request_id=key)
    assert retry.status_code == 200 and retry.json() == lost
    assert hint(client, token, problem_id, request_id=str(uuid4())).json()["quota_remaining"] == 9
