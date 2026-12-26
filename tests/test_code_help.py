import json
from uuid import uuid4

import pytest
import requests
from pydantic import SecretStr

from app.core.config import get_settings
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
                                    "ลองตรวจแถวหน้าคิวด้วย q.front() ครับ", "", None])
def test_reject(reply):
    with pytest.raises(code_help.ChatUnavailable):
        code_help.validate(reply)


def test_disabled_by_default_and_requires_private_configuration(monkeypatch):
    from pydantic import ValidationError

    from app.core.config import Settings

    assert not Settings(_env_file=None).code_help_go
    monkeypatch.setenv("CODE_HELP_GO", "true")
    monkeypatch.setenv("PRACTICE_LOOP", "true")
    for url in ("https://example.invalid", "https://test.modal.run/?key=unsafe", "http://test.modal.run"):
        with pytest.raises(ValidationError):
            Settings(_env_file=None, code_help_url=url, code_help_token="fake", code_help_selection="a" * 64)
    assert Settings(_env_file=None, code_help_url="https://test.modal.run",
                    code_help_token="fake", code_help_selection="a" * 64).code_help_go


def test_submission_to_help(client, problem_id, make_user, db, monkeypatch):
    settings = get_settings().model_copy(update={"practice_loop": True, "code_help_go": True,
                                                  "code_help_selection": "a"*64})
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    monkeypatch.setattr("app.api.judging.get_settings", lambda: settings)
    owner = {"lab_tutor_session": make_user("alice")}
    other = {"lab_tutor_session": make_user("bob")}
    url = f"/api/v1/problems/{problem_id}/chat"
    assert client.get("/api/v1/tutor/capabilities").json()["code_help_languages"] == ["cpp"]
    source = "int main( { // alice alice@example.com"
    submission = client.post("/api/v1/submissions", cookies=owner,
                             json=dict(source_code=source, language="cpp", problem_id=problem_id))
    assert submission.status_code == 202
    work = take_work()
    judging.finish_attempt(db, work.id, "compile_error", [
        dict(example=1, status="compile_error",
             compile_output="missing expression. Did you mean SECRET?\n  1 | // SECRET",
             expected_output="SECRET")
    ], None, None)
    db.commit()
    payload = dict(request_id=str(uuid4()), mode="code", language="cpp", source_code=source,
                   attempt_id=submission.json()["id"], message="ช่วยดูหน่อย")
    assert client.post(url, json=payload).status_code == 401
    assert client.post(url, cookies=owner, json=dict(payload, language="c")).status_code == 422
    prompts = []
    safe = "ลองตรวจวงเล็บบรรทัดแรก แล้วเทียบจำนวนวงเล็บเปิดและปิดครับ"
    replies = iter([None, "ลองเปลี่ยนเป็น 42 ครับ", safe, safe, safe])

    def fake(prompt, settings):
        prompts.append(prompt)
        reply = next(replies)
        if not reply:
            raise code_help.ChatUnavailable
        return reply

    monkeypatch.setattr(code_help, "generate", fake)
    for _ in range(2):
        failure = client.post(url, cookies=owner, json=payload)
        assert failure.status_code == 503 and "42" not in failure.text
        history = client.get(url, cookies=owner).json()
        assert history["quota_remaining"] == 10 and len(history["messages"]) == 1
    for _ in range(2):
        assert client.post(url, cookies=owner, json=payload).json() == {"reply": safe, "quota_remaining": 9}
    assert len(prompts) == 3 and "missing expression" in prompts[-1]
    for changed in ({"source_code": "int changed;"}, {"attempt_id": str(uuid4())}):
        assert client.post(url, cookies=owner, json={**payload, **changed}).status_code == 409
    assert len(prompts) == 3
    assert client.post(url, cookies=owner, json=dict(payload, mode="discuss")).status_code == 409
    assert client.post(url, cookies=other, json=payload).is_success
    assert client.post(url, cookies=owner, json=dict(payload, request_id=str(uuid4()), source_code="int x;")).is_success
    assert all("missing expression" not in p for p in prompts[-2:])
    assert all(word not in str(prompts) for word in ("SECRET", "expected_output", "alice", "hidden_total"))


@pytest.mark.parametrize("failure", ["llama-reply", "plain-thai-repair", "arithmetic-repair", "member-call", "empty",
                                     "malformed", "wrong-selection", "timeout"])
def test_full_submit_withholds_rejected_provider_reply(client, problem_id, make_user, db, monkeypatch, failure):
    selection = "a" * 64
    settings = get_settings().model_copy(update={
        "practice_loop": True, "code_help_go": True, "code_help_selection": selection,
        "code_help_url": "https://model.invalid", "code_help_token": SecretStr("synthetic-token"),
    })
    monkeypatch.setitem(app.dependency_overrides, get_settings, lambda: settings)
    monkeypatch.setattr("app.api.judging.get_settings", lambda: settings)
    cookies = {"lab_tutor_session": make_user("learner-canary")}
    source = "int s=0; for(int x:a) s=x; // student-canary@example.com"
    submission = client.post("/api/v1/submissions", cookies=cookies,
                             json=dict(source_code=source, language="cpp", problem_id=problem_id))
    assert submission.status_code == 202
    work = take_work()
    judging.finish_attempt(db, work.id, "wrong_answer", [
        dict(example=1, status="wrong_answer", expected_output="VISIBLE-ANSWER-CANARY")
    ], None, None)
    db.commit()

    safe = "ลองจดค่าของ s หลังแต่ละรอบ แล้วเทียบกับผลรวมที่คำนวณด้วยมือครับ"
    repair = "ลองเปลี่ยนตัวดำเนินการให้เป็นบวกเท่ากับครับ"
    provider_payload = {
        "llama-reply": {"reply": LLAMA_REHEARSAL_REPLY, "selection": selection},
        "plain-thai-repair": {"reply": repair, "selection": selection},
        "arithmetic-repair": {"reply": "ลองตรวจนิพจน์แล้วให้คูณสองจำนวนแทนครับ", "selection": selection},
        "member-call": {"reply": "ลองตรวจแถวหน้าคิวด้วย q.front() ครับ", "selection": selection},
        "empty": {"reply": "", "selection": selection},
        "wrong-selection": {"reply": safe, "selection": "b" * 64},
    }
    prompts = []

    def post(url, **kwargs):
        prompts.append(kwargs["json"]["prompt"])
        response = requests.Response()
        response.status_code = 200
        response._content_consumed = True
        if len(prompts) == 1:
            if failure == "timeout":
                raise requests.Timeout("synthetic timeout")
            response._content = (
                b"{" if failure == "malformed" else json.dumps(provider_payload[failure]).encode()
            )
        else:
            response._content = json.dumps({"reply": safe, "selection": selection}).encode()
        return response

    monkeypatch.setattr(code_help.requests, "post", post)
    url = f"/api/v1/problems/{problem_id}/chat"
    payload = dict(request_id=str(uuid4()), mode="code", language="cpp",
                   source_code=source, attempt_id=submission.json()["id"], message="ช่วยดูหน่อย")
    rejected = client.post(url, cookies=cookies, json=payload)
    assert rejected.status_code == 503
    assert rejected.json() == {"detail": "Tutor unavailable. Retry with the same request ID."}
    history = client.get(url, cookies=cookies).json()
    assert history["quota_remaining"] == 10
    assert [message["content"] for message in history["messages"]] == [payload["message"]]

    for _ in range(2):
        assert client.post(url, cookies=cookies, json=payload).json() == {"reply": safe, "quota_remaining": 9}
    history = client.get(url, cookies=cookies).json()
    assert history["quota_remaining"] == 9
    assert [message["content"] for message in history["messages"]] == [payload["message"], safe]
    assert len(prompts) == 2 and prompts[0] == prompts[1]
    context = json.loads(prompts[0].split("\n\n", 1)[1])
    assert context["source"].strip() == "int s=0; for(int x:a) s=x;"
    assert context["inputs"] == ["1 2"]
    assert context["verdict"] == "wrong_answer"
    assert context["visible"] == [{"example": 1, "status": "wrong_answer"}]
    assert set(context) == {"statement", "constraints", "inputs", "source", "question",
                            "verdict", "visible", "misconceptions"}
    assert not any(marker in prompts[0] for marker in
                   ("SECRET-IN", "SECRET-OUT", "VISIBLE-ANSWER-CANARY", "student-canary@", "learner-canary"))
