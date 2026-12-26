from app.integrations.judge0 import JudgeResult
from app.worker import execute, take_work

SRC = {"language": "c", "source_code": "int main(){return 0;}"}


class RecordingJudge:
    def __init__(self):
        self.inputs = []

    def run_case(self, language, source, stdin, deadline, want_messages=True):
        self.inputs.append(stdin)
        return JudgeResult("accepted", b"3")


def post(client, path, token, problem_id, **extra):
    return client.post(path, json={"problem_id": problem_id, **SRC}, cookies={"lab_tutor_session": token}, **extra)


def test_judging_requires_session_and_frontend_origin(client, problem_id, make_user):
    assert client.post("/api/v1/runs", json={"problem_id": problem_id, **SRC}).status_code == 401
    token = make_user("a")
    bad_origin = post(client, "/api/v1/runs", token, problem_id, headers={"Origin": "http://evil.example"})
    assert bad_origin.status_code == 403


def test_unknown_problem_and_bad_language_are_rejected(client, problem_id, make_user):
    token = make_user("a")
    assert post(client, "/api/v1/runs", token, 999999).status_code == 404
    bad = client.post("/api/v1/runs", json={"problem_id": problem_id, "language": "py", "source_code": "x"},
                      cookies={"lab_tutor_session": token})
    assert bad.status_code == 422


def test_only_the_owner_can_read_an_attempt(client, problem_id, make_user):
    owner, other = make_user("owner"), make_user("other")
    created = post(client, "/api/v1/submissions", owner, problem_id)
    assert created.status_code == 202
    url = created.headers["Location"]
    assert client.get(url, cookies={"lab_tutor_session": owner}).json()["status"] == "queued"
    assert client.get(url, cookies={"lab_tutor_session": other}).status_code == 404
    assert client.get(url).status_code == 401


def test_per_user_active_attempt_limit(client, problem_id, make_user):
    token = make_user("a")
    codes = [post(client, "/api/v1/runs", token, problem_id).status_code for _ in range(4)]
    assert codes == [202, 202, 202, 429]


def test_run_uses_only_visible_cases_and_submit_adds_hidden(client, problem_id, make_user):
    token = make_user("a")
    post(client, "/api/v1/runs", token, problem_id)
    judge = RecordingJudge()
    assert execute(judge, take_work()).hidden_total is None
    assert judge.inputs == ["1 2"]

    post(client, "/api/v1/submissions", token, problem_id)
    judge = RecordingJudge()
    outcome = execute(judge, take_work())
    assert judge.inputs == ["1 2", "SECRET-IN"]
    assert (outcome.hidden_total, outcome.hidden_passed) == (1, 0)  # fake judge prints "3", not SECRET-OUT


def test_api_never_returns_hidden_data_or_source(client, problem_id, make_user, db):
    from app.repositories import judging

    token = make_user("a")
    created = post(client, "/api/v1/submissions", token, problem_id)
    work = take_work()
    result = execute(RecordingJudge(), work)
    judging.finish_attempt(db, work.id, result.status, result.visible_results, result.hidden_total, result.hidden_passed)
    db.commit()
    body = client.get(created.headers["Location"], cookies={"lab_tutor_session": token}).text
    assert "SECRET" not in body and "int main" not in body
    assert '"hidden_summary":{"passed":0,"total":1}' in body.replace(" ", "")


def test_worker_drops_source_when_claiming(client, problem_id, make_user, db):
    from app.models.judging import Attempt

    post(client, "/api/v1/runs", make_user("a"), problem_id)
    take_work()
    db.expire_all()
    assert db.query(Attempt).one().source_code is None


def test_interrupted_attempt_expires_without_replay_and_drops_source(client, problem_id, make_user, db):
    from sqlalchemy import text

    from app.models.judging import Attempt

    token = make_user("a")
    created = post(client, "/api/v1/submissions", token, problem_id)
    assert take_work() is not None  # claimed: running, source cleared
    # The worker died mid-attempt; its lease passes.
    db.execute(text("UPDATE judging_attempts SET deadline_at = now() - interval '1 second'"))
    db.commit()
    url = created.headers["Location"]
    assert client.get(url, cookies={"lab_tutor_session": token}).json()["status"] == "judging_error"
    assert take_work() is None  # nothing to claim again
    db.expire_all()
    attempt = db.query(Attempt).one()
    assert attempt.status == "judging_error" and attempt.source_code is None


def test_queued_attempt_that_outlives_its_deadline_is_never_judged(client, problem_id, make_user, db):
    from sqlalchemy import text

    from app.models.judging import Attempt

    post(client, "/api/v1/runs", make_user("a"), problem_id)
    db.execute(text("UPDATE judging_attempts SET deadline_at = now() - interval '1 second'"))
    db.commit()
    assert take_work() is None
    db.expire_all()
    attempt = db.query(Attempt).one()
    assert attempt.status == "judging_error" and attempt.source_code is None


def test_result_after_lease_expiry_is_discarded_even_in_old_transaction(client, problem_id, make_user, db):
    from sqlalchemy import text

    from app.repositories import judging

    token = make_user("late")
    post(client, "/api/v1/submissions", token, problem_id)
    work = take_work()
    # now() stays fixed at transaction start. The lease ends before finish_attempt runs.
    db.execute(text("UPDATE judging_attempts SET deadline_at = now() + interval '1 microsecond'"))
    judging.finish_attempt(db, work.id, "accepted", [{"example": 1}], 1, 1, {999: "detected"})
    db.commit()
    assert take_work() is None
    row = db.execute(text("SELECT status, visible_results, hidden_total, source_code FROM judging_attempts")).one()
    assert tuple(row) == ("judging_error", None, None, None)
    assert db.scalar(text("SELECT count(*) FROM practice_mistake_detections")) == 0
