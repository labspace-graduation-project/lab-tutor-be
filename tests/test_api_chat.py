from uuid import uuid4

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import get_settings
from app.integrations import gemini_tutor
from app.main import app

ANSWER = "ลองดูว่าตัวแปร int เริ่มจากค่าใด แล้ว for วนกี่รอบ"


@pytest.fixture
def chat(monkeypatch):
    calls = []

    def fake(system, turns, **kwargs):
        calls.append((system, turns))
        return ANSWER

    monkeypatch.setattr(gemini_tutor, "generate_reply", fake)
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={"tutor_chat": True, "gemini_api_key": SecretStr("fake")}
    )
    monkeypatch.setattr("app.api.judging.get_settings", app.dependency_overrides[get_settings])
    yield calls
    app.dependency_overrides.clear()


def endpoint(pid):
    return f"/api/v1/problems/{pid}/chat"


def send(client, pid, token, **kwargs):
    body = {"message": "ช่วยด้วย", "language": "c", "request_id": str(uuid4()), **kwargs}
    return client.post(endpoint(pid), json=body, cookies={"lab_tutor_session": token})


def test_off(client, problem_id, make_user):
    assert not client.get("/api/v1/tutor/capabilities").json()["chat"]
    assert send(client, problem_id, make_user("a")).status_code == 404


def test_saved_and_private(client, problem_id, make_user, chat):
    a, b, key = make_user("alice"), make_user("bob"), str(uuid4())
    assert client.get(endpoint(problem_id)).status_code == 401
    for _ in range(2):
        result = send(client, problem_id, a, request_id=key, source_code="// alice alice@example.com")
        assert result.json() == {"reply": ANSWER, "quota_remaining": 9}
    assert len(chat) == 1
    assert all(secret not in str(chat) for secret in ("SECRET-IN", "SECRET-OUT", "alice", "@example.com"))
    assert send(client, problem_id, a, request_id=key, message="other").status_code == 409
    for token, roles in [(a, ["student", "tutor"]), (b, [])]:
        data = client.get(endpoint(problem_id), cookies={"lab_tutor_session": token}).json()
        assert [m["role"] for m in data["messages"]] == roles
        assert all(m["request_id"] == key for m in data["messages"])


def test_redaction_preserves_code_identifiers_and_numeric_literals(client, problem_id, make_user, chat):
    token = make_user("alice")
    result = send(
        client, problem_id, token,
        message="alice alice@example.com 0812345678",
        source_code="long alice_total = 1234567890; // alice alice@example.com 0812345678",
    )
    assert result.is_success
    system, turns = chat[0]
    assert "alice_total = 1234567890" in system
    assert "alice@example.com" not in system
    assert "0812345678" not in system
    assert turns == [("student", "[redacted] [redacted] [redacted]")]


def test_failure_retry(client, problem_id, make_user, chat, monkeypatch):
    a, key = make_user("a"), str(uuid4())
    with monkeypatch.context() as patch:
        patch.setattr(gemini_tutor, "generate_reply", lambda *a, **k: "เฉลย int main() {}")
        assert send(client, problem_id, a, request_id=key).status_code == 503
    data = client.get(endpoint(problem_id), cookies={"lab_tutor_session": a}).json()
    assert len(data["messages"]) == 1 and data["quota_remaining"] == 10
    assert send(client, problem_id, a, request_id=key).json()["quota_remaining"] == 9
    assert len(chat[0][1]) == 1


def test_failed_calls_count(client, problem_id, make_user, chat, monkeypatch):
    a = make_user("a")
    monkeypatch.setattr(gemini_tutor, "generate_reply", lambda *a, **k: "")
    for _ in range(8):
        assert send(client, problem_id, a).status_code == 503
    assert send(client, problem_id, a).status_code == 429


def test_ten(client, problem_id, make_user, chat, db):
    a = make_user("a")
    for i in range(10):
        if i == 8:
            db.execute(text("UPDATE audit_events SET created_at=now()-interval '2 minutes'"))
            db.commit()
        assert send(client, problem_id, a).json()["quota_remaining"] == 9-i
    assert send(client, problem_id, a).status_code == 429
    assert len(chat) == 10 and len(chat[-1][1]) == 11


def test_matching_c_diagnostics(client, problem_id, make_user, chat, db):
    from app.repositories import judging
    from app.worker import take_work

    token = make_user("a")
    source = "int main( {"
    result = client.post("/api/v1/runs", cookies={"lab_tutor_session": token},
                         json={"problem_id": problem_id, "language": "c", "source_code": source})
    work = take_work()
    rows = [{"example": 1, "status": "compile_error", "compile_output": "line 1: expected argument"}]
    judging.finish_attempt(db, work.id, "compile_error", rows, None, None)
    db.commit()
    for code in [source + " ", source]:
        assert send(client, problem_id, token, attempt_id=result.json()["id"], source_code=code).is_success
    assert "expected argument" not in chat[0][0]
    assert "expected argument" in chat[1][0]


def test_invalid(client, problem_id, make_user, chat):
    a = make_user("a")
    for fields in ({"message": " "}, {"source_code": "x"*6001}, {"extra": 1}, {"language": "js"}):
        assert send(client, problem_id, a, **fields).status_code == 422
    assert not chat


def test_practice_discussion_excludes_editor_and_previous_turns(client, problem_id, make_user, chat, monkeypatch):
    token = make_user("student")
    assert send(client, problem_id, token, message="previous-canary").is_success
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    assert send(client, problem_id, token, source_code="editor-canary", attempt_id=str(uuid4())).is_success
    system, turns = chat[-1]
    assert turns == [("student", "ช่วยด้วย")]
    assert "canary" not in system and "expected_output" not in system
    assert '"language": "' in system
