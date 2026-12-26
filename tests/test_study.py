from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Event
from time import sleep
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import worker
from app.core.config import StudyRehearsal, get_settings
from app.integrations.judge0 import JudgeResult
from app.repositories import judging, study
from app.repositories.study import follow_up_window
from app.services.judging import Outcome


URL = "/api/v1/me/consents"
INITIAL = "/api/v1/study/initial"
FOLLOW = "/api/v1/study/follow_up"


@pytest.fixture
def participant(client, db, make_user, monkeypatch):
    config = StudyRehearsal(terms="1", privacy="1", research="1", minutes=15)
    monkeypatch.setattr(get_settings(), "study_rehearsal", config)
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    client.cookies.set("lab_tutor_session", make_user("participant"))
    db.execute(text("""
        INSERT INTO practice_study_sessions (user_id, phase, task_id, adult_verified_at)
        SELECT id, phase, gen_random_uuid(), now()
        FROM users CROSS JOIN unnest(ARRAY['initial', 'follow_up']) AS phase
    """))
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


def test_rehearsal_disabled_and_invalid_grants(client, make_user):
    assert client.get(URL).status_code == 401
    client.cookies.set("lab_tutor_session", make_user("guest"))
    assert client.get(INITIAL).status_code == 404
    assert grant(client, "terms").status_code == 403
    assert grant(client, "ai_training").status_code == 422
    assert grant(client, "privacy", "x" * 1025).status_code == 413
    assert client.get(URL).json() == {"versions": {}, "providers": [], "pilot_allowed": False, "history": []}


RESULT = Outcome("accepted", [{"example": 1, "status": "accepted", "stdout": "private-result"}], 1, 1,
                 diagnoses={2_000_000_000: "detected"})  # saving this diagnosis would fail its foreign key


@pytest.fixture
def study_attempt(client, participant, db, problem_id):
    for kind in participant.versions:
        assert grant(client, kind).is_success
    assert client.post(INITIAL + "/start").is_success
    uid = db.scalar(text("SELECT id FROM users"))

    def create(study=True):
        attempt = judging.enqueue(db, uid, problem_id, "submission", "cpp", "study-source", track_tutor_feedback=True)
        if study:
            db.execute(text("""
                INSERT INTO practice_study_attempts (attempt_id, user_id, phase) VALUES (:aid, :uid, 'initial')
            """), {"aid": attempt.id, "uid": uid})
        db.commit()
        return attempt.id

    return create


def stored(db, attempt_id):
    db.rollback()
    return db.execute(text("""
        SELECT a.status, a.source_code, a.visible_results, a.hidden_total, a.tutor_source_digest, s.invalidated_at
        FROM judging_attempts a LEFT JOIN practice_study_attempts s ON s.attempt_id = a.id WHERE a.id = :id
    """), {"id": attempt_id}).one()


def withdraw_research(client):
    grants = client.get(URL).json()["history"]
    grant_id = next(item["id"] for item in grants if item["type"] == "research" and not item["withdrawn_at"])
    return client.post(f"{URL}/{grant_id}/withdraw", json={"request_id": str(uuid4())})


def run_worker(monkeypatch, on_case=lambda: None):
    """Drain the queue with the real worker loop and a fake judge. Returns the sources the judge received."""
    sent, stop, take_work = [], Event(), worker.take_work

    class FakeJudge:
        def run_case(self, language, source, stdin, deadline, want_messages):
            sent.append(source)
            on_case()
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


def test_withdrawal_cancels_queued_study_work_only(client, study_attempt, db, monkeypatch):
    study_id, regular_id = study_attempt(), study_attempt(study=False)
    assert withdraw_research(client).is_success
    row = stored(db, study_id)
    assert row.status == "judging_error" and row.invalidated_at
    assert row.source_code is None and row.tutor_source_digest is None
    assert not grant(client, "research").json()["pilot_allowed"]
    assert set(run_worker(monkeypatch)) == {"study-source"}  # the regular attempt still runs
    assert stored(db, study_id).visible_results is None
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

    assert run_worker(monkeypatch, end_consent)
    row = stored(db, attempt_id)
    assert row.status == "judging_error" and row.invalidated_at
    assert row.visible_results is None and row.hidden_total is None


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
    invalidate, reached, release = study.invalidate, Event(), Event()

    def pause_before_commit(session, uid, attempt=None):
        invalidate(session, uid, attempt)
        reached.set()
        assert release.wait(10)

    monkeypatch.setattr(study, "invalidate", pause_before_commit)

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
    row = stored(db, attempt_id)
    assert row.status == "judging_error" and row.visible_results is None and row.hidden_total is None


def test_race_result_first_is_hidden_after_withdrawal(client, study_attempt, db):
    attempt_id = study_attempt()
    work = worker.take_work()
    with ThreadPoolExecutor(1) as pool:
        with worker.Session(worker.get_engine()) as session, session.begin():
            worker.save_result(session, work, replace(RESULT, diagnoses={}))
            withdrawal = pool.submit(withdraw_research, client)
            wait_for_lock(db)
        assert withdrawal.result(10).is_success
    row = stored(db, attempt_id)
    # Keeping or deleting data collected before withdrawal is an open advisor decision.
    assert row.status == "accepted" and row.invalidated_at and row.tutor_source_digest is None
    assert client.get(f"/api/v1/submissions/{attempt_id}").status_code == 404
