"""Pilot totals from synthetic sessions."""
from sqlalchemy import text

from scripts.study_report import report
from tests.test_study import FOLLOW, INITIAL, participant, run_worker, withdraw_research  # noqa: F401
from tests.test_study_judging import send, shift, tasks  # noqa: F401


def test_counts_each_outcome_apart_from_correctness(client, tasks, db, monkeypatch):  # noqa: F811
    assert report(db)["initial"]["outcomes"] == {"open": 1}
    send(client)
    run_worker(monkeypatch, output=b"WRONG")
    send(client)
    send(client, "runs")
    client.post(INITIAL + "/finish")  # Finish came first, and the timely submission passes afterward
    run_worker(monkeypatch)
    totals = report(db)
    assert totals == {
        "assigned": 1, "withdrew": 0,
        "initial": {"participants": 1, "outcomes": {"finish": 1}, "correct": 1, "submissions": 2,
                    "hint_sets": 0, "hint_steps": 0},
        "follow_up": {"participants": 1, "outcomes": {"not_started": 1}, "correct": 0, "submissions": 0,
                      "hint_sets": 0, "hint_steps": 0}}
    shift(db, 97)
    assert report(db)["follow_up"]["outcomes"] == {"missed": 1}
    db.execute(text("UPDATE practice_study_sessions SET close_reason = 'interrupted' WHERE phase = 'initial'"))
    db.commit()
    after = report(db)
    assert after["initial"]["outcomes"] == {"interrupted": 1}
    assert after["follow_up"]["outcomes"] == {"not_started": 1}  # it never opened, so it was not missed


def test_a_round_that_ran_out_of_time_counts_as_expired(client, tasks, db, monkeypatch):  # noqa: F811
    send(client)
    run_worker(monkeypatch, output=b"WRONG")
    shift(db, 1)
    # Nobody opened the page or clicked Finish, so the row has no close reason.
    assert db.scalar(text("SELECT close_reason FROM practice_study_sessions WHERE phase = 'initial'")) is None
    initial = report(db)["initial"]
    assert (initial["outcomes"], initial["correct"], initial["submissions"]) == ({"expired": 1}, 0, 1)


def test_withdrawn_participants_are_only_counted(client, tasks, db, monkeypatch):  # noqa: F811
    send(client)
    run_worker(monkeypatch)
    withdraw_research(client)
    totals = report(db)
    assert (totals["assigned"], totals["withdrew"]) == (1, 1)
    assert totals["initial"]["participants"] == totals["initial"]["submissions"] == totals["follow_up"]["participants"] == 0
