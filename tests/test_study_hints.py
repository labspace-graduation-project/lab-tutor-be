"""Study code help: initial session only, consent checked, with a simulated model service."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from pydantic import SecretStr
from sqlalchemy import text

from app.core.config import get_settings
from app.integrations import code_help
from tests.test_code_help import SELECTION, SOURCE, provider
from tests.test_study import FOLLOW, INITIAL, grant, participant, run_worker, withdraw_research  # noqa: F401
from tests.test_study_judging import ATTEMPT, send, shift, tasks  # noqa: F401


@pytest.fixture
def help_on(monkeypatch):
    for name, value in {"code_help_go": True, "code_help_selection": SELECTION,
                        "code_help_url": "https://model.invalid", "code_help_token": SecretStr("synthetic")}.items():
        monkeypatch.setattr(get_settings(), name, value)


@pytest.fixture
def failed(client, tasks, help_on, monkeypatch):  # noqa: F811
    """A judged submission that failed the visible example."""
    attempt_id = send(client, source=SOURCE).json()["id"]
    run_worker(monkeypatch, output=b"WRONG")
    return attempt_id


def ask(client, attempt_id, level=1, source=SOURCE, **options):
    return client.post(f"{ATTEMPT}{attempt_id}/hints", json={"level": level, "source_code": source}, **options)


def test_steps_in_order_with_one_call_and_nothing_private(client, failed, db, monkeypatch):
    sent = provider(monkeypatch, 3)
    assert client.get(INITIAL).json()["code_help"] is True
    assert ask(client, failed, 2).status_code == 409
    first = ask(client, failed).json()["hints"]
    assert len(first) == 1 and ask(client, failed).json()["hints"] == first
    assert ask(client, failed, 3).status_code == 409
    assert client.get(ATTEMPT + failed).json()["hints"] == first  # a reloaded page gets shown steps only
    assert len(ask(client, failed, 2, None).json()["hints"]) == 2
    assert len(ask(client, failed, 3, None).json()["hints"]) == 3
    assert len(ask(client, failed, 1).json()["hints"]) == 3  # a late retry never hides a step
    assert len(sent) == 1 and set(sent[0]["json"]) == {"statement", "input", "lines"}
    assert "SECRET" not in str(sent[0]["json"]) and sent[0]["json"]["input"] == "1 2"
    assert db.scalar(text("SELECT count(*) FROM tutoring_messages")) == 0


def test_refuses_code_or_attempts_that_do_not_qualify(client, failed, monkeypatch, make_user):
    sent = provider(monkeypatch)
    assert ask(client, failed, source=SOURCE + " ").status_code == 422
    assert ask(client, failed, source=None).status_code == 422
    assert ask(client, failed, 4).status_code == ask(client, failed, True).status_code == 422
    assert ask(client, failed, headers={"Origin": "https://other.invalid"}).status_code == 403
    run = send(client, "runs", SOURCE).json()["id"]
    waiting = send(client, source=SOURCE).json()["id"]
    assert ask(client, run).status_code == ask(client, waiting).status_code == 422
    run_worker(monkeypatch, output=b"3")  # the visible example passes, the hidden test fails
    assert ask(client, waiting).status_code == 422
    monkeypatch.setattr(get_settings(), "code_help_go", False)
    assert ask(client, failed).status_code == 404 and client.get(INITIAL).json()["code_help"] is False
    monkeypatch.setattr(get_settings(), "code_help_go", True)
    client.cookies.set("lab_tutor_session", make_user("other"))
    assert ask(client, failed).status_code == 403
    assert not sent


def test_a_failed_call_can_be_retried_and_calls_are_limited(client, failed, monkeypatch):
    provider(monkeypatch, 503, 413, None, *[503] * 5)
    assert [ask(client, failed).status_code for _ in range(9)] == [503, 422, *[503] * 6, 429]
    assert client.get(ATTEMPT + failed).json()["hints"] == []


@pytest.mark.parametrize("ending, code", [("withdraw", 403), ("finish", 409), ("notice", 403)])
def test_a_reply_that_arrives_too_late_is_discarded(client, failed, participant, db, monkeypatch, ending, code):  # noqa: F811
    def select(payload, settings):
        if ending == "withdraw":
            withdraw_research(client)
        elif ending == "finish":
            client.post(INITIAL + "/finish")
        else:
            monkeypatch.setattr(participant, "research", "2")
        return 3

    monkeypatch.setattr(code_help, "select_line", select)
    assert ask(client, failed).status_code == code
    assert db.scalar(text("SELECT count(*) FROM practice_study_hints")) == 0


def test_two_requests_at_once_share_one_answer(client, failed, monkeypatch):
    both, lines = Barrier(2, timeout=20), [1, 3]

    def select(payload, settings):
        both.wait()
        return lines.pop()

    monkeypatch.setattr(code_help, "select_line", select)
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda _: ask(client, failed), range(2)))
    assert [r.status_code for r in replies] == [200, 200] and replies[0].json() == replies[1].json()


def test_withdrawal_erases_steps_but_keeps_the_count(client, failed, db, monkeypatch):
    provider(monkeypatch, 3)
    ask(client, failed)
    withdraw_research(client)
    assert ask(client, failed, 2).status_code == client.get(ATTEMPT + failed).status_code == 403
    assert db.execute(text("SELECT steps, revealed FROM practice_study_hints")).one() == ([], 1)


def test_steps_are_hidden_once_the_session_closes(client, failed, monkeypatch):
    provider(monkeypatch, 3)
    ask(client, failed)
    client.post(INITIAL + "/finish")
    assert client.get(ATTEMPT + failed).json()["hints"] == [] and ask(client, failed, 2).status_code == 409


def test_follow_up_attempts_are_refused(client, failed, db, monkeypatch):
    sent = provider(monkeypatch)
    client.post(INITIAL + "/finish")
    shift(db, 73)
    assert client.post(FOLLOW + "/start").json()["code_help"] is False
    later = send(client, source=SOURCE, base=FOLLOW).json()["id"]
    run_worker(monkeypatch, output=b"WRONG")
    assert ask(client, later).status_code == 404 and ask(client, failed).status_code == 409
    assert client.get(ATTEMPT + later).json()["hints"] == [] and not sent
