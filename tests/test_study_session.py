"""Staff assignment and outage records, with synthetic accounts and tasks."""
import sys
from uuid import uuid4

import pytest
from sqlalchemy import text

from scripts import study_session
from scripts.study_session import Refused, assign, interrupt
from tests.test_study import FOLLOW, INITIAL, grant, participant, run_worker, withdraw_research  # noqa: F401
from tests.test_study_judging import send, shift


@pytest.fixture
def person(client, participant, db):  # noqa: F811
    """A participant whose sessions were cleared, and two imported tasks."""
    uid = db.scalar(text("SELECT max(user_id) FROM practice_study_sessions"))
    pair = db.scalars(text("SELECT task_id FROM practice_study_sessions ORDER BY phase DESC")).all()
    db.execute(text("DELETE FROM practice_study_sessions"))
    db.commit()
    return uid, pair


def begin(client, db, person):
    assign(db, person[0], *person[1])
    db.commit()
    for kind in ("terms", "privacy", "research"):
        assert grant(client, kind).is_success
    assert client.post(INITIAL + "/start").is_success


def test_preview_then_assign_once(client, db, person, monkeypatch, capsys):
    uid, pair = person
    command = ["study_session", "assign", str(uid), *map(str, pair), "--adult-verified"]
    assert grant(client, "terms").status_code == 403
    monkeypatch.setattr(sys, "argv", command)
    study_session.main()
    assert "Nothing changed" in capsys.readouterr().out
    assert db.scalar(text("SELECT count(*) FROM practice_study_sessions")) == 0
    monkeypatch.setattr(sys, "argv", [*command, "--apply"])
    study_session.main()
    assert grant(client, "terms").is_success
    with pytest.raises(SystemExit):
        study_session.main()
    assert "Already assigned" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", command[:-1])  # adulthood must be confirmed each time
    with pytest.raises(SystemExit):
        study_session.main()


def test_refuses_bad_tasks_accounts_and_withdrawn_people(client, db, person):
    uid, (first, second) = person
    for args, reason in [((uid, first, first), "different"), ((uid, first, uuid4()), "imported"), ((10**9, first, second), "account")]:
        with pytest.raises(Refused, match=reason):
            assign(db, *args)
        db.rollback()
    begin(client, db, person)
    withdraw_research(client)
    db.execute(text("DELETE FROM practice_study_sessions"))
    db.commit()
    with pytest.raises(Refused, match="cannot rejoin"):
        assign(db, uid, first, second)


def test_interruption_closes_the_session_and_keeps_the_follow_up_shut(client, db, person):
    begin(client, db, person)
    interrupt(db, person[0], "initial")
    db.commit()
    assert client.get(INITIAL).json()["state"] == "interrupted" and send(client).status_code == 409
    shift(db, 73)
    assert client.get(FOLLOW).json()["state"] == "locked"
    with pytest.raises(Refused, match="already closed"):
        interrupt(db, person[0], "initial")


def test_an_outage_can_be_recorded_after_time_ran_out(client, db, person):
    begin(client, db, person)
    with pytest.raises(Refused, match="not started"):
        interrupt(db, person[0], "follow_up")
    shift(db, 1)
    client.post(INITIAL + "/finish")
    assert client.get(INITIAL).json()["state"] == "expired"
    interrupt(db, person[0], "initial")
    db.commit()
    body = client.get(INITIAL).json()
    assert body["state"] == "interrupted" and body["closed_at"] == body["deadline_at"]


def test_a_pass_or_finish_stands(client, db, person, monkeypatch):
    begin(client, db, person)
    send(client)
    run_worker(monkeypatch)
    with pytest.raises(Refused, match="passed"):
        interrupt(db, person[0], "initial")
    db.rollback()
    shift(db, 73)
    assert client.post(FOLLOW + "/start").is_success
    db.execute(text("UPDATE practice_study_sessions SET close_reason = 'expired' WHERE phase = 'initial'"))
    with pytest.raises(Refused, match="follow-up already started"):
        interrupt(db, person[0], "initial")
