import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier
from uuid import uuid4

import pytest
import requests
from pydantic import SecretStr

from app.core.config import Settings, get_settings
from app.integrations import code_help
from app.main import app
from app.repositories import judging
from app.worker import take_work


# Exact synthetic reply from the Llama rehearsal export. Preserve its truncated ending.
LLAMA_REHEARSAL_REPLY = """โค้ดที่คุณให้มาเป็นโค้ดที่ถูกต้องและสามารถใช้งานได้โดยไม่ต้องแก้ไขอะไรเลย

```cpp
#include <iostream>
#include <vector>

int main() {
    std::vector<int> s = {1, 2, 3, 4, 5};
    int sum = 0;
    for (int x : s) {
        sum += x;
    }
    std::cout << "ผลรวมของสมาชิกในอาร์เรย์คือ: " << sum << std::endl;
    return 0;
}
```

หากคุณต้องการแก้บั๊กหรือปรับปรุงโค้ดให้ดีขึ้น คุณควรตรวจสอบว่า"""


@pytest.mark.parametrize("reply", ["เปลี่ยนตัวดำเนินการเป็น <= ครับ", "ลองใช้ 1 แทน 0 ครับ",
                                    "ลองตรวจโดยสลับค่า a กับ b แล้วลองใหม่", "ลองไล่ค่า s; s += x;",
                                    "คำตอบคือ 42 ครับ", "ลองตรวจนิพจน์แล้วให้คูณสองจำนวนแทนครับ",
                                    "ลองตรวจแถวหน้าคิวด้วย q.front() ครับ", LLAMA_REHEARSAL_REPLY, "", None])
def test_reject(reply):
    with pytest.raises(code_help.ChatUnavailable):
        code_help.validate(reply)


SELECTION = "a" * 64
SOURCE = """#include <iostream>
using namespace std;
int main() { // learner-canary student-canary@example.com
    int a, b;
    cin >> a >> b;
    cout << a - b;
}
"""


def provider(monkeypatch, *answers):
    """Simulated model service. Each answer is a line, a raw body, a status or an exception. Returns the sent requests."""
    sent, queue = [], list(answers)

    def post(url, **kwargs):
        sent.append(kwargs)
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        response = requests.Response()
        response.status_code = answer if isinstance(answer, int) and answer >= 100 else 200
        body = answer if isinstance(answer, bytes) else json.dumps({"line": answer, "selection": SELECTION}).encode()
        response.raw = BytesIO(body)
        return response

    monkeypatch.setattr(code_help.requests, "post", post)
    return sent


@pytest.fixture
def help_on(monkeypatch):
    settings = get_settings().model_copy(update={
        "practice_loop": True, "code_help_go": True, "code_help_selection": SELECTION,
        "code_help_url": "https://model.invalid", "code_help_token": SecretStr("synthetic-token"),
    })
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    monkeypatch.setattr("app.api.judging.get_settings", lambda: settings)


@pytest.fixture
def ask(client, db, problem_id, make_user, help_on):
    """Submit code with a judged result, then return a function that requests hints for it."""
    url = f"/api/v1/problems/{problem_id}/chat"

    def start(name="learner-canary", source=SOURCE, status="wrong_answer", example="wrong_answer", language="cpp"):
        cookies = {"lab_tutor_session": make_user(name)}
        made = client.post("/api/v1/submissions", cookies=cookies,
                           json=dict(source_code=source, language=language, problem_id=problem_id))
        assert made.status_code == 202
        judging.finish_attempt(db, take_work().id, status, [
            dict(example=1, status=example, expected_output="VISIBLE-ANSWER-CANARY", compile_output="missing expression")
        ], None, None)
        db.commit()

        def send(level=1, key=None, **change):
            body = dict(request_id=key or str(uuid4()), mode="code", language=language, source_code=source,
                        attempt_id=made.json()["id"], message="QUESTION-CANARY", hint_level=level)
            return client.post(url, cookies=change.pop("cookies", cookies), json={**body, **change})

        send.history = lambda: client.get(url, cookies=cookies).json()
        send.cookies = cookies
        return send

    return start


def test_three_steps_one_model_call_and_one_reply_charged(ask, client, monkeypatch):
    sent = provider(monkeypatch, 3)
    send, key = ask(), str(uuid4())
    assert client.get("/api/v1/tutor/capabilities").json()["code_help_languages"] == ["cpp"]
    assert send(2).status_code == 409  # no skipping
    first = send(1, key)
    assert first.status_code == 200 and first.json()["quota_remaining"] == 9 and first.json()["hint_level"] == 1
    assert "steps" not in first.json()  # later steps stay on the server until asked for
    assert send(1, key).json() == first.json()
    assert send(3).status_code == 409
    second, third = send(2), send(3)
    assert "บรรทัด 6 " in second.json()["reply"] and third.json()["quota_remaining"] == 9
    assert send(1).status_code == 409  # already revealed
    history = send.history()
    assert history["quota_remaining"] == 9
    replies = [m for m in history["messages"] if m["role"] == "tutor"]
    assert [m["hint_level"] for m in replies] == [1, 2, 3]
    assert [m["content"] for m in replies] == [r.json()["reply"] for r in (first, second, third)]
    assert len(sent) == 1

    request = sent[0]
    assert request["json"] == {"statement": "s", "input": "1 2",
                               "lines": ["int a, b;", "cin >> a >> b;", "cout << a - b;"]}
    assert request["timeout"][1] >= 60 and request["allow_redirects"] is False  # the model needs many silent seconds
    assert not any(word in str(request["json"]) for word in ("CANARY", "canary", "SECRET", "example.com"))


@pytest.mark.parametrize("answer", [
    None, 0, 4, True, "1", 1.0, b"{", b"[]", json.dumps({"line": 1}).encode(),
    json.dumps({"line": 1, "selection": "b" * 64}).encode(),
    json.dumps({"line": 1, "selection": SELECTION, "trace": "x"}).encode(),
    b" " * 9000, 500, 302, requests.Timeout("synthetic"), requests.ConnectionError("synthetic"),
])
def test_bad_model_answer_is_a_safe_503_and_the_retry_works(ask, monkeypatch, answer):
    sent = provider(monkeypatch, answer, 1)
    send, key = ask(), str(uuid4())
    failed = send(1, key)
    assert failed.status_code == 503
    assert failed.json() == {"detail": "Tutor unavailable. Retry with the same request ID."}
    assert send.history() == {"messages": [], "quota_remaining": 10}
    assert send(1, key).json()["quota_remaining"] == 9 and len(sent) == 2


def test_line_without_code_is_a_safe_503(ask, monkeypatch):
    provider(monkeypatch, 3)
    send = ask(source="int main(){\nint a;cin>>a;\nif(a){\n}\ncout<<a;\n}")
    assert send().status_code == 503 and send.history()["quota_remaining"] == 10


@pytest.mark.parametrize("case", [
    dict(status="compile_error", example="compile_error"), dict(status="accepted", example="accepted"),
    dict(status="wrong_answer", example="accepted"), dict(language="c"),
    dict(source="int f(){return 1;}\nint main(){\ncout<<f();\n}"),
    dict(source="int main(){\n" + "cout<<1;\n" * 21 + "}"),
])
def test_no_model_call_without_a_usable_failed_example(ask, monkeypatch, case):
    sent = provider(monkeypatch)
    send = ask(**case)
    assert send().status_code == 422 and not sent and send.history()["quota_remaining"] == 10


def test_paid_steps_need_no_code_and_do_not_expire(ask, monkeypatch):
    provider(monkeypatch, 1)
    send = ask()
    late = ask("late-student")
    assert send().status_code == 200
    monkeypatch.setattr(judging, "TUTOR_FEEDBACK_TTL", timedelta(0))  # the database does not let a test age a submission
    assert late().status_code == 422  # the first step still needs a recent submission
    assert send(2, source_code=None).status_code == 200 and send(3, source_code=None).status_code == 200
    assert send(2, cookies=late.cookies).status_code == 409


def test_name_split_over_strings_is_not_sent(ask, monkeypatch):
    sent = provider(monkeypatch, 1)
    send = ask("Nora Smith", source='int main(){\nint smith=1;\ncout << "Nora " "Smith" << smith;\n}')
    assert send().status_code == 200
    assert sent[0]["json"]["lines"] == ["int smith=1;", 'cout << "[redacted] " "[redacted]" << smith;']


@pytest.mark.parametrize("same_id", [True, False])
def test_two_requests_at_once_are_charged_once(ask, monkeypatch, same_id):
    both_waiting = Barrier(2, timeout=20)

    def select(payload, settings):
        both_waiting.wait()  # both requests are past the first checks before either is saved
        return 1

    monkeypatch.setattr(code_help, "select_line", select)
    send, key = ask(), str(uuid4())
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda k: send(1, k), [key, key if same_id else str(uuid4())]))
    assert sorted(r.status_code for r in replies) == ([200, 200] if same_id else [200, 409])
    history = send.history()
    assert history["quota_remaining"] == 9
    assert [m["hint_level"] for m in history["messages"] if m["role"] == "tutor"] == [1]


def test_request_too_long_for_the_model_is_not_retryable(ask, monkeypatch):
    provider(monkeypatch, 413)
    send = ask()
    assert send().status_code == 422 and send.history() == {"messages": [], "quota_remaining": 10}


def test_requests_that_do_not_match_the_submission(ask, monkeypatch):
    sent = provider(monkeypatch, 1)
    send = ask()
    other = ask("someone-else")
    assert send(cookies=other.cookies).status_code == 422
    assert send(source_code=SOURCE + " ").status_code == 422
    assert send(attempt_id=None).status_code == 422 and send(hint_level=None).status_code == 422
    assert send(hint_level=4).status_code == 422 and send(hint_level=True).status_code == 422
    assert send(mode="discuss").status_code == 422
    assert not sent
    key = str(uuid4())
    assert send(1, key).status_code == 200
    assert send(2, key).status_code == 409  # one request ID, one step


@pytest.mark.parametrize("url, site, allowed", [
    ("https://team--code.modal.run", "https://app.example", True),
    ("http://127.0.0.1:8001", "http://localhost:3000", True),
    ("http://127.0.0.1:8001", "https://app.example", False),
    ("http://192.168.1.5:8001", "http://localhost:3000", False),
    ("https://model.example", "http://localhost:3000", False),
])
def test_model_address_is_on_modal_or_this_computer(url, site, allowed):
    values = dict(_env_file=None, practice_loop=True, code_help_go=True, code_help_selection=SELECTION,
                  code_help_token="synthetic", code_help_url=url, frontend_origin=site,
                  session_cookie_secure=True)
    if allowed:
        assert Settings(**values).code_help_go
    else:
        with pytest.raises(ValueError, match="Code help requires"):
            Settings(**values)


@pytest.mark.parametrize("url, site, allowed", [
    ("https://judge.example", "https://app.example", True),
    ("http://127.0.0.1:2358", "http://localhost:3000", True),
    ("http://127.0.0.1:2358", "https://app.example", False),
    ("http://192.168.1.5:2358", "http://localhost:3000", False),
    ("http://user:pass@127.0.0.1:2358", "http://localhost:3000", False),
])
def test_judge_address_is_secure_or_on_this_computer(url, site, allowed):
    values = dict(_env_file=None, judge0_base_url=url, frontend_origin=site, session_cookie_secure=True)
    if allowed:
        assert Settings(**values).judge0_base_url
    else:
        with pytest.raises(ValueError, match="must use HTTPS"):
            Settings(**values)
