from uuid import uuid4

import pytest
from sqlalchemy import text

from app.integrations import gemini_tutor
from tests.test_api_chat import ANSWER, chat
from tests.test_api_practice import practice_data
from tests.test_study import FOLLOW, INITIAL, grant, participant, run_worker, withdraw_research
from tests.test_study_judging import shift, tasks


@pytest.mark.parametrize("phase", [INITIAL, FOLLOW])
def test_other_tab_cannot_judge_or_request_help(client, tasks, db, problem_id, chat, make_user, phase):
    if phase == FOLLOW:
        assert client.post(INITIAL + "/finish").is_success
        shift(db, 73)
        assert client.post(FOLLOW + "/start").is_success
    problem = f"/api/v1/problems/{problem_id}"
    code = {"problem_id": problem_id, "language": "cpp", "source_code": "demo"}
    for route in ("runs", "submissions"):
        assert client.post(f"/api/v1/{route}", json=code).status_code == 423
    for route in ("chat", "hints"):
        assert client.get(f"{problem}/{route}").status_code == 423
    assert client.post(problem + "/hints", json={"level": 1, "language": "cpp"}).status_code == 423
    for mode in ("discuss", "code"):
        question = {"mode": mode, "language": "cpp", "message": "help", "request_id": str(uuid4())}
        assert client.post(problem + "/chat", json=question).status_code == 423
    assert not chat
    assert db.scalar(text("SELECT count(*) FROM judging_attempts")) == 0
    assert client.get(phase + "/task").is_success
    client.cookies.set("lab_tutor_session", make_user("other"))
    assert client.post("/api/v1/runs", json=code).status_code == 202


@pytest.mark.parametrize("ending", ["finish", "expiry", "withdraw"])
def test_practice_resumes_after_session(client, tasks, db, problem_id, practice_data, ending):
    skill = f"/api/v1/skills/{practice_data[1]}"
    assert client.get(skill + "/lesson").status_code == 423
    assert client.get(skill + "/check").status_code == 423
    body = {"item_id": practice_data[2][0], "answer": "x", "request_id": str(uuid4())}
    assert client.post(skill + "/check/answers", json=body).status_code == 423
    assert db.scalar(text("SELECT count(*) FROM practice_check_answers")) == 0
    if ending == "finish":
        assert client.post(INITIAL + "/finish").is_success
    elif ending == "expiry":
        shift(db, 1)
    else:
        assert withdraw_research(client).is_success
    assert client.get(skill + "/lesson").is_success
    assert client.post(skill + "/check/answers", json=body).is_success


def test_session_start_during_discussion_discards_reply(client, participant, chat, problem_id, monkeypatch):
    for kind in participant.versions:
        assert grant(client, kind).is_success

    def start_session(*args, **kwargs):
        assert client.post(INITIAL + "/start").is_success
        return ANSWER

    monkeypatch.setattr(gemini_tutor, "generate_reply", start_session)
    url = f"/api/v1/problems/{problem_id}/chat"
    question = {"language": "cpp", "message": "help", "request_id": str(uuid4())}
    assert client.post(url, json=question).status_code == 423
    assert client.post(INITIAL + "/finish").is_success
    assert ANSWER not in client.get(url).text


def test_regular_result_polling_pauses_during_each_session(client, participant, db, problem_id, monkeypatch):
    for kind in participant.versions:
        assert grant(client, kind).is_success
    code = {"problem_id": problem_id, "language": "cpp", "source_code": "synthetic"}
    created = client.post("/api/v1/submissions", json=code)
    assert created.status_code == 202
    poll = created.headers["Location"]
    assert client.post(INITIAL + "/start").is_success
    run_worker(monkeypatch, output=b"regular-output")
    for phase in (INITIAL, FOLLOW):
        if phase == FOLLOW:
            shift(db, 73)
            assert client.post(FOLLOW + "/start").is_success
        blocked = client.get(poll)
        assert blocked.status_code == 423 and "regular-output" not in blocked.text
        assert client.post(phase + "/finish").is_success
        restored = client.get(poll)
        assert restored.status_code == 200 and "regular-output" in restored.text
