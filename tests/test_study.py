from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Event
from time import sleep
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import worker
from app.core import config as settings_module
from app.core.config import StudyRehearsal, get_settings
from app.integrations.judge0 import JudgeResult
from app.repositories import judging, study
from app.repositories.study import follow_up_window
from app.services.judging import Outcome


URL = "/api/v1/me/consents"
INITIAL = "/api/v1/study/initial"
FOLLOW = "/api/v1/study/follow_up"


@pytest.fixture
def participant(client, db, make_user, make_problem, monkeypatch, tmp_path):
    for kind in ("terms", "privacy", "research"):
        for version in "12":
            (tmp_path / f"{kind}-{version}.md").write_text(f"ข้อความ {kind} {version}", "utf-8")
    monkeypatch.setattr(settings_module, "NOTICES", tmp_path)
    config = StudyRehearsal(terms="1", privacy="1", research="1", minutes=15)
    monkeypatch.setattr(get_settings(), "study_rehearsal", config)
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    client.cookies.set("lab_tutor_session", make_user("participant"))
    db.execute(text("""
        WITH problem AS (UPDATE problems SET published = false WHERE id = ANY(:pids) RETURNING id, title),
        task AS (INSERT INTO practice_study_tasks (id, problem_id) SELECT gen_random_uuid(), id FROM problem
                 RETURNING id, problem_id)
        INSERT INTO practice_study_sessions (user_id, phase, task_id, adult_verified_at)
        SELECT users.id, problem.title, task.id, now()
        FROM users, task JOIN problem ON problem.id = task.problem_id
    """), {"pids": [make_problem("initial"), make_problem("follow_up")]})
    db.commit()
    return config


def grant(client, kind, version="1"):
    return client.post(URL, json={"type": kind, "version": version, "request_id": str(uuid4())})


def test_consent_ownership_and_retries(client, participant, make_user):
    assert client.post(INITIAL + "/start").status_code == 403
    assert grant(client, "terms", "old").status_code == 409
    body = {"type": "terms", "version": "1", "request_id": str(uuid4())}
    assert client.post(URL, json=body, headers={"Origin": "https://other.invalid"}).status_code == 403
    first = client.post(URL, json=body).json()
    assert client.post(URL, json=body).json() == first
    assert grant(client, "terms").json() == first
    assert client.post(URL, json={**body, "type": "research"}).status_code == 409
    assert set(first["history"][0]) == {"id", "type", "version", "accepted_at", "withdrawn_at"}
    client.cookies.set("lab_tutor_session", make_user("other"))
    assert client.get(URL).json()["history"] == []
    assert grant(client, "privacy").status_code == 403
    assert client.post(f"{URL}/{first['history'][0]['id']}/withdraw",
                       json={"request_id": str(uuid4())}).status_code == 404


def test_duplicate_grant_retry_after_withdrawal_cannot_create_consent(client, participant):
    original = grant(client, "research").json()
    duplicate = {"type": "research", "version": "1", "request_id": str(uuid4())}
    assert client.post(URL, json=duplicate).json() == original
    path = f"{URL}/{original['history'][0]['id']}/withdraw"
    withdrawn = client.post(path, json={"request_id": str(uuid4())}).json()
    retry = {"request_id": str(uuid4())}
    assert client.post(path, json=retry).json() == withdrawn
    assert client.post(URL, json=duplicate).json() == withdrawn
    assert client.post(URL, json={**duplicate, "type": "terms"}).status_code == 409
    fresh = grant(client, "research").json()
    assert len(fresh["history"]) == 2 and not fresh["pilot_allowed"]
    assert client.post(f"{URL}/{fresh['history'][-1]['id']}/withdraw", json=retry).status_code == 409


def test_session_admission_refresh_and_permanent_exit(client, participant, monkeypatch):
    for kind in participant.versions:
        assert grant(client, kind).status_code == 200
    assert client.get(URL).json()["pilot_allowed"]
    assert client.post(FOLLOW + "/start").status_code == 409
    opened = client.post(INITIAL + "/start").json()
    assert opened["state"] == "open" and opened["language"] == "cpp"
    assert client.post(INITIAL + "/start").json() == opened
    monkeypatch.setattr(participant, "research", "2")
    assert client.get(INITIAL).status_code == 403
    refreshed = grant(client, "research", "2").json()
    assert client.get(INITIAL).json() == opened
    monkeypatch.setattr(get_settings(), "practice_loop", False)
    endpoint = f"{URL}/{refreshed['history'][-1]['id']}/withdraw"
    body = {"request_id": str(uuid4())}
    withdrawn = client.post(endpoint, json=body).json()
    assert withdrawn["history"][-1]["withdrawn_at"]
    assert client.post(endpoint, json=body).json() == withdrawn
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    assert not grant(client, "research", "2").json()["pilot_allowed"]
    assert client.get(INITIAL).status_code == 403


def test_follow_up_uses_finish_time(client, participant, db):
    for kind in participant.versions:
        grant(client, kind)
    client.post(INITIAL + "/start")
    finished = client.post(INITIAL + "/finish").json()
    assert finished["state"] == "finish"
    assert client.post(INITIAL + "/start").json() == finished
    assert client.get(FOLLOW).json()["state"] == "locked"
    db.execute(text("""
        UPDATE practice_study_sessions SET started_at=started_at-interval '95 hours',
            deadline_at=deadline_at-interval '95 hours', closed_at=closed_at-interval '95 hours'
        WHERE phase='initial'
    """))
    db.commit()
    assert client.post(FOLLOW + "/start").json()["state"] == "open"


def test_follow_up_uses_elapsed_hours_after_expiry():
    close = datetime.now(timezone.utc)
    initial = SimpleNamespace(started_at=close - timedelta(minutes=15), deadline_at=close,
                              closed_at=None, close_reason=None)
    assert follow_up_window(initial, close) == (close + timedelta(hours=72), close + timedelta(hours=96))


def test_expired_session_and_missed_window_do_not_restart(client, participant, db):
    for kind in participant.versions:
        grant(client, kind)
    db.execute(text("""
        UPDATE practice_study_sessions SET started_at=now()-interval '97 hours',
            deadline_at=now()-interval '96 hours' WHERE phase='initial'
    """))
    db.commit()
    expired = client.post(INITIAL + "/start").json()
    assert expired["state"] == "expired"
    assert expired["closed_at"] == expired["deadline_at"]
    assert client.get(FOLLOW).json() == {"state": "missed"}
    assert client.post(FOLLOW + "/start").status_code == 409


def test_notice_texts_are_shown_and_required(client, participant, monkeypatch):
    assert client.get(URL).json()["notices"] == {
        "terms": "ข้อความ terms 1", "privacy": "ข้อความ privacy 1", "research": "ข้อความ research 1"}
    monkeypatch.setattr(participant, "privacy", "2")
    assert client.get(URL).json()["notices"]["privacy"] == "ข้อความ privacy 2"
    versions = {"terms": "1", "privacy": "1", "research": "1", "minutes": 30}
    (settings_module.NOTICES / "terms-empty.md").write_text(" \n", "utf-8")
    for bad in ("9", "empty", "../terms-1", ""):
        with pytest.raises(ValidationError):
            StudyRehearsal(**{**versions, "terms": bad})


def test_approved_texts_can_live_outside_the_repository(tmp_path):
    for kind in ("terms", "privacy", "research"):
        (tmp_path / f"{kind}-9.md").write_text(f"นอก {kind}", "utf-8")
    config = StudyRehearsal(terms="9", privacy="9", research="9", minutes=30, folder=tmp_path)
    assert config.notices["terms"] == "นอก terms"
    assert config.versions == {"terms": "9", "privacy": "9", "research": "9"}


def test_demo_notices_are_included():
    demo = StudyRehearsal(terms="demo", privacy="demo", research="demo", minutes=30)
    assert all("ข้อความตัวอย่าง" in notice for notice in demo.notices.values())


def test_rehearsal_disabled_and_invalid_grants(client, make_user):
    assert client.get(URL).status_code == 401
    client.cookies.set("lab_tutor_session", make_user("guest"))
    assert client.get(INITIAL).status_code == 404
    assert grant(client, "terms").status_code == 403
    assert grant(client, "ai_training").status_code == 422
    assert grant(client, "privacy", "x" * 1025).status_code == 413
    assert client.get(URL).json() == {"versions": {}, "notices": {}, "providers": [], "pilot_allowed": False, "history": []}


RESULT = Outcome("accepted", [{"example": 1, "status": "accepted", "stdout": "private-result"}], 1, 1,
                 diagnoses={2_000_000_000: "detected"})  # saving this diagnosis would fail its foreign key


@pytest.fixture
def study_attempt(client, participant, db, problem_id):
    for kind in participant.versions:
        assert grant(client, kind).is_success
    assert client.post(INITIAL + "/start").is_success
    uid = db.scalar(text("SELECT id FROM users"))

    def create(linked=True):
        attempt = judging.enqueue(db, uid, problem_id, "submission", "cpp", "study-source", track_tutor_feedback=True)
        if linked:
            study.link_attempt(db, attempt.id, uid, "initial", get_settings().study_versions)
        db.commit()
        return attempt.id

    return create


def stored(db, attempt_id):
    db.rollback()
    return db.execute(text("""
        SELECT a.status, a.source_code, a.visible_results, a.hidden_total, a.tutor_source_digest, s.invalidated_at
        FROM judging_attempts a LEFT JOIN practice_study_attempts s ON s.attempt_id = a.id WHERE a.id = :id
    """), {"id": attempt_id}).one()


def erased(db, attempt_id):
    """Nothing about the work is left, only the assignment."""
    db.rollback()
    assert not db.scalar(text("SELECT count(*) FROM judging_attempts WHERE id = :id"), {"id": attempt_id})
    assert not db.scalar(text("SELECT count(*) FROM practice_study_attempts"))
    assert not db.scalar(text("SELECT count(*) FROM practice_mistake_detections"))
    rows = db.execute(text("SELECT started_at, deadline_at, closed_at, close_reason FROM practice_study_sessions")).all()
    assert rows == [(None,) * 4] * 2
    return True


def withdraw_research(client):
    grants = client.get(URL).json()["history"]
    grant_id = next(item["id"] for item in grants if item["type"] == "research" and not item["withdrawn_at"])
    return client.post(f"{URL}/{grant_id}/withdraw", json={"request_id": str(uuid4())})


def run_worker(monkeypatch, on_case=lambda: None, output=None):
    """Drain the queue with the real worker loop and a fake judge. Returns the sources the judge received."""
    sent, stop, take_work = [], Event(), worker.take_work

    class FakeJudge:
        def run_case(self, language, source, stdin, deadline, want_messages):
            sent.append(source)
            on_case()
            if output:
                return JudgeResult("accepted", output)
            return JudgeResult("accepted", b"SECRET-OUT" if stdin == "SECRET-IN" else b"3")

    def take_until_empty():
        work = take_work()
        with worker.Session(worker.get_engine()) as db:
            if not db.scalar(text("SELECT count(*) FROM judging_attempts WHERE status = 'queued'")):
                stop.set()
            else:
                worker.wake.set()
        return work

    monkeypatch.setattr(worker, "Judge0", lambda *args: FakeJudge())
    monkeypatch.setattr(worker, "take_work", take_until_empty)
    worker.wake.set()
    worker.main(stop)
    return sent


def test_withdrawal_deletes_queued_study_work_only(client, study_attempt, db, monkeypatch):
    study_id, regular_id = study_attempt(), study_attempt(linked=False)
    assert withdraw_research(client).is_success
    assert erased(db, study_id)
    assert not grant(client, "research").json()["pilot_allowed"]
    assert set(run_worker(monkeypatch)) == {"study-source"}  # the regular attempt still runs
    assert erased(db, study_id)
    assert stored(db, regular_id).visible_results


def test_worker_rechecks_consent_when_it_takes_study_work(client, study_attempt, db, participant, monkeypatch):
    attempt_id = study_attempt()
    # A changed notice sends no request, so only the worker can notice it.
    monkeypatch.setattr(participant, "research", "2")
    assert run_worker(monkeypatch) == []
    assert stored(db, attempt_id).status == "judging_error"
    assert grant(client, "research", "2").json()["pilot_allowed"]
    assert run_worker(monkeypatch) == [] and stored(db, attempt_id).invalidated_at


@pytest.mark.parametrize("setting", ["study_rehearsal", "practice_loop"])
def test_study_work_never_runs_while_the_study_is_off(study_attempt, db, monkeypatch, setting):
    attempt_id = study_attempt()
    monkeypatch.setattr(get_settings(), setting, None if setting == "study_rehearsal" else False)
    assert run_worker(monkeypatch) == []
    assert stored(db, attempt_id).status == "judging_error"


@pytest.mark.parametrize("change", ["withdraw", "version"])
def test_result_is_discarded_when_consent_ends_during_judging(
    client, study_attempt, db, participant, monkeypatch, change
):
    attempt_id, done = study_attempt(), []

    def end_consent():
        if not done:
            done.append(True)
            if change == "withdraw":
                assert withdraw_research(client).is_success
            else:
                monkeypatch.setattr(participant, "research", "2")

    # One case was already with the judge. The second case must not follow it.
    assert run_worker(monkeypatch, end_consent) == ["study-source"]
    if change == "withdraw":
        assert erased(db, attempt_id)
        return
    row = stored(db, attempt_id)
    assert row.status == "judging_error" and row.invalidated_at
    assert row.visible_results is None and row.hidden_total is None


@pytest.mark.parametrize("policy", ["retain", "delete"])
def test_removal_after_claim_stops_dispatch(client, study_attempt, db, policy):
    from scripts.remove_participant import remove

    attempt_id = study_attempt()
    work = worker.take_work()
    uid = db.scalar(text("SELECT user_id FROM judging_attempts WHERE id=:id"), {"id": attempt_id})
    assert withdraw_research(client).is_success
    remove(db, uid, policy)
    db.commit()

    judge = Mock()
    result = worker.execute(judge, work)
    judge.run_case.assert_not_called()
    assert result.status == "judging_error"


def test_first_case_is_not_sent_when_consent_ends_after_the_claim(client, study_attempt, db):
    attempt_id = study_attempt()
    work = worker.take_work()
    assert withdraw_research(client).is_success
    judge = Mock()
    result = worker.execute(judge, work)
    judge.run_case.assert_not_called()
    assert result.status == "judging_error" and erased(db, attempt_id)


@pytest.mark.parametrize("claimed", [False, True])
def test_new_notice_cannot_revive_an_attempt_from_the_old_one(
    client, study_attempt, db, participant, monkeypatch, claimed
):
    attempt_id = study_attempt()
    work = worker.take_work() if claimed else None
    monkeypatch.setattr(participant, "research", "2")
    # Consent is current again before the worker looks, but the attempt belongs to the old notice.
    assert grant(client, "research", "2").json()["pilot_allowed"]
    if claimed:
        with worker.Session(worker.get_engine()) as session, session.begin():
            worker.save_result(session, work, RESULT)
    else:
        assert run_worker(monkeypatch) == []
    row = stored(db, attempt_id)
    assert row.status == "judging_error" and row.invalidated_at and row.visible_results is None


def test_regular_help_never_uses_a_study_attempt(client, study_attempt, db, problem_id, monkeypatch):
    study_id, regular_id = study_attempt(), study_attempt(linked=False)
    run_worker(monkeypatch)
    uid = db.scalar(text("SELECT id FROM users"))
    for attempt_id, usable in ((study_id, False), (regular_id, True)):
        args = db, attempt_id, uid, problem_id, "study-source"
        assert bool(judging.tutor_visible_feedback(*args)) is usable
        assert bool(judging.code_help_submission(*args)) is usable


def test_study_feedback_never_reaches_a_saved_hint(client, study_attempt, db, problem_id, monkeypatch):
    from app.integrations import qwen_tutor

    attempt_id = study_attempt()
    assert run_worker(monkeypatch, output=b"study-output")
    settings = get_settings()
    monkeypatch.setattr(settings, "practice_loop", False)
    monkeypatch.setattr(settings, "qwen_cpp_pilot", True)
    received = []

    def reply(level, context, code, feedback):
        received.append((context, feedback))
        # Consent ends while the model is answering, before the reply is saved.
        assert withdraw_research(client).is_success
        return f"seen: {feedback}"

    monkeypatch.setattr(qwen_tutor, "generate_hint", reply)
    url = f"/api/v1/problems/{problem_id}/hints"
    answer = client.post(url, json={"level": 1, "language": "cpp", "source_code": "study-source",
                                    "attempt_id": str(attempt_id), "request_id": str(uuid4())})
    assert answer.is_success and received
    assert "study-output" not in str(received) + answer.text + client.get(url).text
    assert received[0][1] == []


def test_rollback_refuses_while_study_attempts_exist(study_attempt, db):
    from alembic import command
    from alembic.config import Config

    attempt_id = study_attempt()
    db.rollback()  # an open read would block the schema change
    try:
        with pytest.raises(DBAPIError, match="study attempts exist"):
            command.downgrade(Config("alembic.ini"), "0017_consent_receipts")
        assert db.scalar(text("SELECT count(*) FROM practice_study_attempts")) == 1
        db.execute(text("DELETE FROM judging_attempts WHERE id = :id"), {"id": attempt_id})
        db.commit()
        command.downgrade(Config("alembic.ini"), "0017_consent_receipts")
        assert db.scalar(text("SELECT to_regclass('practice_study_attempts')")) is None
    finally:
        db.rollback()
        command.upgrade(Config("alembic.ini"), "head")


def test_consented_study_result_is_saved_but_not_public(client, study_attempt, db, monkeypatch):
    attempt_id = study_attempt()
    assert run_worker(monkeypatch)
    assert stored(db, attempt_id).status == "accepted" and not stored(db, attempt_id).invalidated_at
    assert client.get(f"/api/v1/submissions/{attempt_id}").status_code == 404
    assert client.get("/api/v1/me/submissions").json() == []
    assert client.get("/api/v1/me/progress").json()["solved_problem_ids"] == []


def wait_for_lock(db):
    for _ in range(100):
        db.rollback()
        if db.scalar(text("""
            SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() AND wait_event_type = 'Lock'
        """)):
            return
        sleep(0.05)
    pytest.fail("The two transactions did not meet")


def test_race_withdrawal_first_discards_the_result(client, study_attempt, db, monkeypatch):
    attempt_id = study_attempt()
    work = worker.take_work()
    erase, reached, release = study.erase, Event(), Event()

    def pause_before_commit(session, uid):
        erase(session, uid)
        reached.set()
        assert release.wait(10)

    monkeypatch.setattr(study, "erase", pause_before_commit)

    def save():
        with worker.Session(worker.get_engine()) as session, session.begin():
            worker.save_result(session, work, RESULT)

    with ThreadPoolExecutor(2) as pool:
        withdrawal = pool.submit(withdraw_research, client)
        try:
            assert reached.wait(10)
            # The worker still sees valid consent here, because the withdrawal has not committed.
            saving = pool.submit(save)
            wait_for_lock(db)
        finally:
            release.set()
        saving.result(10)
        assert withdrawal.result(10).is_success
    assert erased(db, attempt_id)


def test_race_result_first_is_deleted_by_the_withdrawal(client, study_attempt, db):
    attempt_id = study_attempt()
    work = worker.take_work()
    with ThreadPoolExecutor(1) as pool:
        with worker.Session(worker.get_engine()) as session, session.begin():
            worker.save_result(session, work, replace(RESULT, diagnoses={}))
            withdrawal = pool.submit(withdraw_research, client)
            wait_for_lock(db)
        assert withdrawal.result(10).is_success
    assert erased(db, attempt_id)
    assert client.get(f"/api/v1/submissions/{attempt_id}").status_code == 404


def test_attempt_without_consent_cannot_be_linked(client, study_attempt, db):
    assert withdraw_research(client).is_success
    with pytest.raises(ValueError, match="consent"):
        study_attempt()
    db.rollback()
