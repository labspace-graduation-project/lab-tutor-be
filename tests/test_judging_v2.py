"""Judging and progress run on the platform v2 attempt tables without changing the API contract."""
from pathlib import Path

import pytest
from sqlalchemy import text

from app import worker
from app.integrations.judge0 import JudgeResult

COOKIE = "lab_tutor_session"
CODE = {"language": "cpp", "source_code": "int main() { return 0; }"}
ANSWERS = {"1 2": b"3", "SECRET-IN": b"SECRET-OUT"}


class FakeJudge:
    """Stands in for Judge0: prints the right answer, or a wrong one when told to."""

    def __init__(self, wrong: bool = False):
        self.wrong, self.seen = wrong, []

    def run_case(self, language, source, stdin, deadline):
        self.seen.append(stdin)
        return JudgeResult("accepted", b"0" if self.wrong else ANSWERS[stdin])


def post(client, token, kind, problem_id):
    res = client.post(f"/api/v1/{kind}", json={"problem_id": problem_id, **CODE}, cookies={COOKIE: token})
    assert res.status_code == 202
    return res.json()


def judge_one(judge):
    work = worker.take_work()
    assert work is not None
    result = worker.execute(judge, work)
    from sqlalchemy.orm import Session

    from app.db.session import get_engine
    from app.repositories import judging

    with Session(get_engine()) as db, db.begin():
        judging.finish_attempt(db, work.id, result.status, result.visible_results, result.hidden_total, result.hidden_passed)


def row(db, attempt_id):
    db.rollback()  # see what the worker committed
    return db.execute(text(
        "SELECT state::text, outcome::text, submission_payload IS NOT NULL AS has_payload, "
        "source_sha256, public_feedback ->> 'outcome_code' AS code FROM practice_attempts WHERE id = :id"
    ), {"id": attempt_id}).one()


def test_submission_round_trip_hides_private_cases_and_records_progress(client, problem_id, make_user, db):
    token = make_user("a")
    queued = post(client, token, "submissions", problem_id)
    assert queued["status"] == "queued" and queued["hidden_summary"] is None
    assert row(db, queued["id"]).has_payload  # the worker needs the source while it is pending

    judge = FakeJudge()
    judge_one(judge)
    assert judge.seen == ["1 2", "SECRET-IN"]  # visible example first, then the hidden test

    done = client.get(f"/api/v1/submissions/{queued['id']}", cookies={COOKIE: token})
    body = done.json()
    assert body["status"] == "accepted" and body["hidden_summary"] == {"passed": 1, "total": 1}
    assert body["visible_results"] == [{"example": 1, "status": "accepted", "stdout": "3"}]
    final = row(db, queued["id"])
    assert (final.state, final.outcome, final.has_payload, final.source_sha256) == ("completed", "passed", False, None)

    progress = client.get("/api/v1/me/progress", cookies={COOKIE: token}).json()
    assert progress["solved_problem_ids"] == [problem_id] and progress["submissions"] == 1
    listed = client.get("/api/v1/me/submissions", cookies={COOKIE: token}).json()
    assert [(a["id"], a["status"], a["kind"]) for a in listed] == [(queued["id"], "accepted", "submission")]
    assert db.scalar(text("SELECT completion_attempt_id::text FROM learner_unit_progress")) == queued["id"]
    for response in (done, client.get("/api/v1/me/progress", cookies={COOKIE: token}), client.get("/api/v1/me/submissions", cookies={COOKIE: token})):
        assert "SECRET" not in response.text


def test_wrong_answer_is_needs_work_and_does_not_complete_the_problem(client, problem_id, make_user, db):
    token = make_user("a")
    attempt = post(client, token, "submissions", problem_id)
    judge_one(FakeJudge(wrong=True))
    body = client.get(f"/api/v1/submissions/{attempt['id']}", cookies={COOKIE: token}).json()
    assert body["status"] == "wrong_answer" and body["hidden_summary"] == {"passed": 0, "total": 1}
    assert row(db, attempt["id"]).outcome == "needs_work"
    assert client.get("/api/v1/me/progress", cookies={COOKIE: token}).json()["solved_problem_ids"] == []
    assert db.scalar(text("SELECT completed_at FROM learner_unit_progress")) is None


def test_run_uses_visible_examples_only_and_never_completes_the_problem(client, problem_id, make_user, db):
    token = make_user("a")
    attempt = post(client, token, "runs", problem_id)
    judge = FakeJudge()
    judge_one(judge)
    body = client.get(f"/api/v1/submissions/{attempt['id']}", cookies={COOKIE: token}).json()
    assert judge.seen == ["1 2"] and body["status"] == "accepted" and body["hidden_summary"] is None
    assert db.scalar(text("SELECT completed_at FROM learner_unit_progress")) is None


def test_attempts_are_private_to_their_owner(client, problem_id, make_user):
    attempt = post(client, make_user("a"), "submissions", problem_id)
    other = client.get(f"/api/v1/submissions/{attempt['id']}", cookies={COOKIE: make_user("b")})
    assert other.status_code == 404


def test_an_expired_attempt_reads_as_judging_error_and_drops_the_source(client, problem_id, make_user, db):
    token = make_user("a")
    attempt = post(client, token, "submissions", problem_id)
    db.execute(text("UPDATE practice_attempts SET deadline_at = now() - interval '1 second'"))
    db.commit()
    assert client.get(f"/api/v1/submissions/{attempt['id']}", cookies={COOKIE: token}).json()["status"] == "judging_error"
    assert worker.take_work() is None  # expiry runs before claiming
    final = row(db, attempt["id"])
    assert (final.state, final.outcome, final.has_payload, final.code) == ("failed", None, False, "judging_error")


def test_a_lab_withdrawn_while_queued_ends_as_judging_error(client, problem_id, make_user, db):
    token = make_user("a")
    attempt = post(client, token, "submissions", problem_id)
    db.execute(text("UPDATE problems SET published = false"))
    db.commit()
    judge = FakeJudge()
    judge_one(judge)
    assert judge.seen == []
    assert client.get(f"/api/v1/submissions/{attempt['id']}", cookies={COOKIE: token}).json()["status"] == "judging_error"
    assert row(db, attempt["id"]).has_payload is False


def test_reconcile_migration_imports_late_legacy_attempts_once(problem_id, make_user, db):
    make_user("a")
    user_id = db.scalar(text("SELECT id FROM users"))
    db.execute(text(
        "INSERT INTO judging_attempts (id, user_id, problem_id, kind, language, status, deadline_at, "
        "visible_results, hidden_total, hidden_passed, created_at, updated_at) VALUES "
        "(gen_random_uuid(), :u, :p, 'submission', 'cpp', 'accepted', now(), "
        "'[{\"example\": 1, \"status\": \"accepted\", \"stdout\": \"3\", \"extra\": \"x\"}]', 1, 1, now(), now()), "
        "(gen_random_uuid(), :u, :p, 'submission', 'cpp', 'running', now(), NULL, NULL, NULL, now(), now())"
    ), {"u": user_id, "p": problem_id})
    db.commit()
    sql = (Path(__file__).resolve().parents[1] / "migrations/sql/0013_judging_v2_reconcile.sql").read_text()
    for _ in range(2):  # a second run must change nothing
        db.execute(text(sql))
        db.commit()
    states = db.execute(text("SELECT state::text, outcome::text FROM practice_attempts ORDER BY state")).all()
    assert states == [("completed", "passed"), ("failed", None)]
    assert db.scalar(text("SELECT count(*) FROM attempt_check_results")) == 2
    assert db.scalar(text("SELECT public_feedback::text FROM practice_attempts WHERE state = 'completed'")).count("extra") == 0
    assert db.scalar(text("SELECT completed_at IS NOT NULL FROM learner_unit_progress")) is True


def test_tutor_sees_visible_feedback_only_for_the_exact_source(client, problem_id, make_user, db, monkeypatch):
    from app.core.config import get_settings
    from app.integrations import qwen_tutor
    from app.main import app

    pilot = get_settings().model_copy(update={"qwen_cpp_pilot": True})
    app.dependency_overrides[get_settings] = lambda: pilot
    monkeypatch.setattr("app.api.judging.get_settings", lambda: pilot)  # the judging route reads settings directly
    contexts = []

    def generate(level, context, code, feedback):
        contexts.append((context, feedback))
        return "A hint."

    monkeypatch.setattr(qwen_tutor, "generate_hint", generate)
    try:
        token = make_user("a")
        attempt = post(client, token, "runs", problem_id)
        judge_one(FakeJudge(wrong=True))

        def hint(source):
            body = {"level": 1, "language": "cpp", "source_code": source, "attempt_id": attempt["id"]}
            res = client.post(f"/api/v1/problems/{problem_id}/hints", json=body, cookies={COOKIE: token})
            assert res.status_code == 200 and "SECRET" not in res.text

        hint(CODE["source_code"])  # the exact source that was run
        hint(CODE["source_code"] + " ")  # edited since: the old verdict no longer applies
    finally:
        app.dependency_overrides.clear()
    (_, matched), (_, edited) = contexts
    assert matched == [{"visible_example": 1, "status": "wrong_answer", "stdout_excerpt": "0"}]
    assert edited == []
    assert all("SECRET" not in str(context) for context, _ in contexts)
