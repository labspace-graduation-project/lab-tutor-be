"""Study Run, Submit and results, with synthetic tasks and a fake judge."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from uuid import uuid4

import pytest
from pydantic import AnyHttpUrl
from sqlalchemy import text

from app import worker
from app.core.config import get_settings
from app.integrations.judge0 import JudgeUnavailable
from app.repositories import judging, study
from tests.test_study import FOLLOW, INITIAL, grant, participant, run_worker, withdraw_research  # noqa: F401

ATTEMPT = "/api/v1/study/attempts/"


@pytest.fixture
def tasks(client, participant, db):  # noqa: F811
    """The private problem of each session. The initial session is open."""
    ids = dict(db.execute(text("SELECT title, id FROM problems")).tuples().all())
    for kind in participant.versions:
        assert grant(client, kind).is_success
    assert client.post(INITIAL + "/start").is_success
    return ids


def send(client, kind="submissions", source="study-source", key=None, base=INITIAL, **extra):
    return client.post(f"{base}/{kind}", json={"source_code": source, "request_id": key or str(uuid4()), **extra})


def shift(db, hours, phase="initial"):
    db.rollback()
    db.execute(text("""
        UPDATE practice_study_sessions SET started_at = started_at - make_interval(hours => :h),
            deadline_at = deadline_at - make_interval(hours => :h),
            closed_at = closed_at - make_interval(hours => :h) WHERE phase = :phase
    """), {"h": hours, "phase": phase})
    db.commit()


def add_label(db, problem_id):
    """Let the fake judge's wrong answer match one diagnostic pattern."""
    db.execute(text("""
        WITH skill AS (
            INSERT INTO practice_skills (course_id, slug, name, position) SELECT course_id, 'study-' || id, 'Study', id
            FROM problems WHERE id = :pid RETURNING id
        ), mistake AS (
            INSERT INTO practice_mistake_types (skill_id, code, label, priority)
            SELECT id, 'synthetic', 'Synthetic label', 1 FROM skill RETURNING id
        )
        INSERT INTO practice_diagnostic_patterns (hidden_test_id, mistake_type_id, output)
        SELECT hidden_tests.id, mistake.id, 'HIDDEN-WRONG' FROM hidden_tests, mistake WHERE problem_id = :pid
    """), {"pid": problem_id})
    db.commit()


def test_task_is_private_and_needs_an_open_session(client, tasks, db, make_user):
    task = client.get(INITIAL + "/task")
    assert task.headers["cache-control"] == "no-store"
    assert task.json() == {
        "title": "initial", "statement": "s", "constraints": "c", "language": "cpp", "starter_code": "cpp",
        "visible_examples": [{"input": "1 2", "expected_output": "3"}]}
    pid = tasks["initial"]
    assert client.get(f"/api/v1/problems/{pid}").status_code == 404
    assert client.post("/api/v1/submissions", json={
        "problem_id": pid, "language": "cpp", "source_code": "x"}).status_code == 404
    assert client.get(FOLLOW + "/task").status_code == 409

    db.execute(text("UPDATE problems SET published = true WHERE id = :pid"), {"pid": pid})
    db.commit()
    assert client.get(INITIAL + "/task").status_code == send(client).status_code == 404

    client.post(INITIAL + "/finish")
    assert client.get(INITIAL + "/task").status_code == 409
    client.cookies.set("lab_tutor_session", make_user("other"))
    assert client.get(INITIAL + "/task").status_code == 403


def test_run_and_submit_through_the_worker(client, tasks, db, monkeypatch, make_user):
    run, submitted = send(client, "runs"), send(client)
    assert run.status_code == submitted.status_code == 202
    assert run.json()["submissions_left"] == 5 and submitted.json()["submissions_left"] == 4
    assert run_worker(monkeypatch) == ["study-source"] * 3  # Run sends one case, Submit two
    body = client.get(ATTEMPT + submitted.json()["id"])
    assert body.json() == {
        "id": submitted.json()["id"], "kind": "submission", "language": "cpp", "status": "accepted",
        "visible_results": [{"example": 1, "status": "accepted", "stdout": "3"}],
        "hidden_summary": {"passed": 1, "total": 1}, "compile_output": None, "misconceptions": [], "hints": [],
        "phase": "initial", "submissions_left": 4}
    assert client.get(ATTEMPT + run.json()["id"]).json()["hidden_summary"] is None
    assert "SECRET" not in body.text
    for url in ("/api/v1/submissions/" + run.json()["id"], ATTEMPT + str(uuid4())):
        assert client.get(url).status_code == 404
    assert submitted.json()["id"] not in client.get("/api/v1/me/submissions").text
    client.cookies.set("lab_tutor_session", make_user("other"))
    assert client.get(ATTEMPT + run.json()["id"]).status_code == 403


def test_pass_closes_the_session_when_it_was_submitted(client, tasks, db, monkeypatch):
    first = send(client).json()["id"]
    run_worker(monkeypatch)
    state = client.get(INITIAL).json()
    received = db.scalar(text("SELECT received_at FROM practice_study_attempts WHERE attempt_id = :id"), {"id": first})
    closed = db.scalar(text("SELECT closed_at FROM practice_study_sessions WHERE phase = 'initial'"))
    assert state["state"] == "passed" and closed == received
    assert send(client).status_code == send(client, "runs").status_code == 409


def test_run_that_passes_does_not_close_the_session(client, tasks, monkeypatch):
    send(client, "runs")
    run_worker(monkeypatch)
    assert client.get(INITIAL).json()["state"] == "open"


@pytest.mark.parametrize("ending", ["finish", "expired"])
def test_late_pass_keeps_the_earlier_close(client, tasks, db, monkeypatch, ending):
    attempt_id = send(client).json()["id"]

    def end():
        if ending == "finish":
            assert client.post(INITIAL + "/finish").is_success
        else:
            # Submitted in time, but the time limit passes while the judge is still working.
            db.rollback()
            db.execute(text("UPDATE practice_study_sessions SET deadline_at = clock_timestamp() WHERE phase = 'initial'"))
            db.commit()

    run_worker(monkeypatch, on_case=end)
    assert client.get(INITIAL).json()["state"] == ending
    assert client.get(ATTEMPT + attempt_id).json()["status"] == "accepted"


def test_later_submission_judged_first_does_not_move_the_close(client, tasks, db):
    first, second = send(client).json()["id"], send(client).json()["id"]
    works = {str(work.id): work for work in (worker.take_work(), worker.take_work())}
    result = worker.Outcome("accepted", [{"example": 1, "status": "accepted", "stdout": "3"}], 1, 1)
    for attempt_id in (second, first):
        with worker.Session(worker.get_engine()) as session, session.begin():
            worker.save_result(session, works[attempt_id], result)
    assert db.scalar(text("""
        SELECT closed_at = (SELECT received_at FROM practice_study_attempts WHERE attempt_id = :first)
        FROM practice_study_sessions WHERE phase = 'initial'
    """), {"first": first})


def wait_for_lock(db):
    for _ in range(100):
        db.rollback()
        if db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                          " AND datname = current_database()")):
            return
        worker.sleep(0.05)
    pytest.fail("Nothing waited for a lock")


def test_overdue_attempt_being_claimed_keeps_its_slot(client, tasks, db, monkeypatch):
    monkeypatch.setattr(study, "SUBMISSION_LIMIT", 1)
    send(client)
    db.execute(text("UPDATE judging_attempts SET deadline_at = clock_timestamp() + interval '400 milliseconds'"))
    db.commit()
    with ThreadPoolExecutor(1) as pool, worker.Session(worker.get_engine()) as session:
        assert judging.claim_next(session)
        session.flush()  # claimed with a new lease, but other connections still see an overdue queued row
        worker.sleep(0.5)
        second = pool.submit(send, client)
        wait_for_lock(db)
        session.commit()
        assert second.result(10).json()["detail"] == "No submissions left"


def test_start_without_a_task_does_not_use_up_the_round(client, tasks, db):
    client.post(INITIAL + "/finish")
    shift(db, 73)
    db.execute(text("UPDATE problems SET published = true WHERE id = :pid"), {"pid": tasks["follow_up"]})
    db.commit()
    assert client.post(FOLLOW + "/start").status_code == 404
    assert client.get(FOLLOW).json() == {"state": "ready"}


def test_status_restores_the_latest_attempts(client, tasks):
    assert client.get(INITIAL).json()["latest"] == {}
    send(client)
    run, submitted = send(client, "runs").json()["id"], send(client).json()["id"]
    assert client.get(INITIAL).json()["latest"] == {"run": run, "submission": submitted}


def test_finish_racing_a_pass_does_not_replace_it(client, tasks, db, monkeypatch):
    attempt_id = send(client).json()["id"]
    work = worker.take_work()
    result = worker.Outcome("accepted", [{"example": 1, "status": "accepted", "stdout": "3"}], 1, 1)
    with ThreadPoolExecutor(1) as pool, worker.Session(worker.get_engine()) as session:
        worker.save_result(session, work, result)  # holds the session row
        finishing = pool.submit(client.post, INITIAL + "/finish")
        wait_for_lock(db)
        session.commit()
        assert finishing.result(10).json()["state"] == "passed"
    assert client.get(ATTEMPT + attempt_id).json()["status"] == "accepted"


def test_five_judged_submissions(client, tasks, monkeypatch):
    for left in (4, 3, 2, 1, 0):
        assert send(client).json()["submissions_left"] == left
        run_worker(monkeypatch, output=b"wrong")
    assert send(client).json()["detail"] == "No submissions left"
    assert send(client, "runs").status_code == 202


def test_judge_failure_gives_the_slot_back(client, tasks, monkeypatch):
    def fail():
        raise JudgeUnavailable

    monkeypatch.setattr(study, "SUBMISSION_LIMIT", 1)
    failed = send(client).json()
    assert failed["submissions_left"] == 0 and send(client).status_code == 409
    run_worker(monkeypatch, on_case=fail)
    assert client.get(ATTEMPT + failed["id"]).json()["submissions_left"] == 1
    assert send(client).status_code == 202


def test_two_requests_cannot_share_the_last_slot(client, tasks, db, monkeypatch):
    monkeypatch.setattr(study, "SUBMISSION_LIMIT", 1)
    with ThreadPoolExecutor(2) as pool:
        codes = sorted(response.status_code for response in pool.map(lambda _: send(client), range(2)))
    assert codes == [202, 409]


def test_retry_returns_the_same_attempt(client, tasks, db, monkeypatch):
    key = str(uuid4())
    first = send(client, key=key).json()
    assert send(client, key=key).json() == first
    assert send(client, key=key, source="other").status_code == 409
    assert send(client, "runs", key=key).status_code == 409
    client.post(INITIAL + "/finish")
    assert send(client, key=key).json()["id"] == first["id"]
    assert db.scalar(text("SELECT count(*) FROM judging_attempts")) == 1


def test_consent_loss_hides_results_and_blocks_work(client, tasks, db, participant, monkeypatch):  # noqa: F811
    done = send(client, source="wrong").json()["id"]
    run_worker(monkeypatch, output=b"HIDDEN-WRONG")
    assert client.get(ATTEMPT + done).json()["status"] == "wrong_answer"
    monkeypatch.setattr(participant, "privacy", "2")
    assert client.get(ATTEMPT + done).status_code == send(client).status_code == 403
    grant(client, "privacy", "2")
    assert client.get(ATTEMPT + done).status_code == 403  # admitted under the old notice
    assert client.get(INITIAL + "/task").is_success
    assert withdraw_research(client).is_success
    for response in (send(client), client.get(INITIAL + "/task"), client.get(ATTEMPT + done)):
        assert response.status_code == 403


def test_labels_are_withheld_while_the_follow_up_is_open(client, tasks, db, monkeypatch):
    for pid in tasks.values():
        add_label(db, pid)
    label = [{"code": "synthetic", "label": "Synthetic label"}]
    initial = send(client).json()["id"]
    run_worker(monkeypatch, output=b"HIDDEN-WRONG")
    assert client.get(ATTEMPT + initial).json()["misconceptions"] == label
    client.post(INITIAL + "/finish")
    shift(db, 73)
    assert client.post(FOLLOW + "/start").json()["submissions_left"] == 5
    follow_up = send(client, base=FOLLOW).json()["id"]
    run_worker(monkeypatch, output=b"HIDDEN-WRONG")
    for attempt_id in (initial, follow_up):
        body = client.get(ATTEMPT + attempt_id).json()
        assert body["status"] == "wrong_answer" and "misconceptions" not in body
    client.post(FOLLOW + "/finish")
    assert client.get(ATTEMPT + follow_up).json()["misconceptions"] == label


def test_bad_requests(client, tasks, monkeypatch):
    assert send(client, source=" ").status_code == send(client, source="a\x00").status_code == 422
    assert send(client, problem_id=1).status_code == 422
    assert send(client, source="ก" * 20000).status_code == 422
    assert client.post(INITIAL + "/runs", json={"source_code": "x", "request_id": str(uuid4())},
                       headers={"Origin": "https://other.invalid"}).status_code == 403
    monkeypatch.setattr(get_settings(), "practice_loop", False)
    assert send(client).status_code == client.get(INITIAL + "/task").status_code == 404


@pytest.mark.parametrize("kind", ["runs", "submissions"])
def test_public_judge_rejected_before_enqueue(client, tasks, db, monkeypatch, kind):
    monkeypatch.setattr(get_settings(), "judge0_base_url", AnyHttpUrl("https://ce.judge0.com./"))
    assert send(client, kind).status_code == 503
    assert db.scalar(text("SELECT count(*) FROM judging_attempts")) == 0


def test_public_worker_cannot_send_private_cases(client, tasks, db):
    from app.integrations.judge0 import Judge0

    attempt = send(client).json()
    work = worker.take_work()
    settings = get_settings().model_copy(update={"judge0_base_url": AnyHttpUrl("https://ce.judge0.com")})
    http = Mock()
    result = worker.execute(Judge0(http, settings), work)
    http.request.assert_not_called()
    assert result.status == "judging_error"
    worker.save_result(db, work, result)
    db.commit()
    assert client.get(ATTEMPT + attempt["id"]).json()["submissions_left"] == 5
