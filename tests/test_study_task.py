import json
from uuid import UUID

import pytest
from sqlalchemy import text

from app import worker
from app.integrations.judge0 import JudgeResult
from app.repositories import study
from app.seed_first_lab import seed_first_lab
from app.study_task import MAX_TASK_CASES, load_task
from tests.test_study import INITIAL, grant, participant  # noqa: F401
from tests.test_study_judging import ATTEMPT, send

CANARY = "PRIVATE-TASK-CANARY"


class SyntheticJudge:
    """The reference adds two numbers. The starter subtracts them."""

    def __init__(self):
        self.calls = 0

    def run_case(self, language, source, stdin, deadline, *, want_messages=False):
        self.calls += 1
        assert language == "cpp"
        a, b = map(int, stdin.split())
        if source == "slow":
            return JudgeResult("time_limit", b"")
        return JudgeResult("accepted", str(a + b if source == "reference" else a - b).encode())


@pytest.fixture
def files(db, tmp_path):
    seed_first_lab(db)
    db.commit()
    data = {
        "title": CANARY, "statement": "Add two numbers", "constraints": "Small",
        "mistakes": {"wrong_sign": "ป้ายจำลอง"},
        "visible_examples": [{"input": "1 2", "expected_output": "3"}],
        "hidden_tests": [{"input": "5 3", "expected_output": "8", "wrong_outputs": {"wrong_sign": "2"}},
                         {"input": "7 1", "expected_output": "8"}],
    }
    (tmp_path / "reference.cpp").write_text("reference")
    (tmp_path / "starter.cpp").write_text("starter")

    def write(**changes):
        (tmp_path / "task.json").write_text(json.dumps({**data, **changes}), encoding="utf-8")
        return tmp_path

    write()
    return write


def counts(db):
    return db.execute(text("""
        SELECT (SELECT count(*) FROM problems WHERE NOT published), (SELECT count(*) FROM practice_study_tasks),
               (SELECT count(*) FROM practice_skills)
    """)).one()


def test_import_is_private_and_repeatable(client, db, files, make_user, import_catalog):
    judge = SyntheticJudge()
    task_id = load_task(db, files(), judge)
    calls = judge.calls
    assert load_task(db, files(), judge) == task_id and judge.calls == calls
    assert tuple(counts(db)) == (1, 1, 1)
    assert load_task(db, files(title="Second"), judge) != task_id

    import_catalog()  # the public catalog copy must not reveal it either
    client.cookies.set("lab_tutor_session", make_user("student"))
    pid = db.scalar(text("SELECT problem_id FROM practice_study_tasks WHERE id = :id"), {"id": task_id})
    course = db.scalar(text("SELECT course_id FROM problems WHERE id = :id"), {"id": pid})
    pages = [client.get(f"/api/v1{path}") for path in (
        f"/courses/{course}/problems?limit=100", "/me/recommendations", "/me/progress", f"/courses/{course}/skills")]
    assert all(page.status_code in (200, 404) and CANARY not in page.text and "Study task" not in page.text
               for page in pages)
    assert client.get(f"/api/v1/problems/{pid}").status_code == 404


@pytest.mark.parametrize("changes", [
    {"mistakes": {}},
    {"mistakes": {"wrong_sign": "a", "unused": "b"}},
    {"hidden_tests": [{"input": "5 3", "expected_output": "8", "wrong_outputs": {"wrong_sign": "8\n"}}]},
    {"hidden_tests": [{"input": "5 3", "expected_output": "9", "wrong_outputs": {"wrong_sign": "2"}}]},
    {"hidden_tests": [{"input": "5 3", "expected_output": "8", "wrong_outputs": {"wrong_sign": "0"}}]},
    {"hidden_tests": [{"input": "1 2", "expected_output": "3", "wrong_outputs": {"wrong_sign": "-1"}}]},
    {"hidden_tests": [{"input": f"{n} 9", "expected_output": str(n + 9), "wrong_outputs": {"wrong_sign": str(n - 9)}}
                      for n in range(MAX_TASK_CASES)]},
    {"extra": 1},
], ids=["no-label", "unused-label", "same-output", "bad-answer", "undetected", "repeated", "too-many", "unknown-field"])
def test_invalid_tasks_leave_nothing_behind(db, files, changes):
    with pytest.raises(ValueError):
        load_task(db, files(**changes), SyntheticJudge())
    db.rollback()
    assert tuple(counts(db)) == (0, 0, 0)


def test_starter_must_fail(db, files):
    directory = files(mistakes={}, hidden_tests=[{"input": "5 3", "expected_output": "8"}])
    (directory / "starter.cpp").write_text("reference")
    with pytest.raises(ValueError, match="must compile and fail"):
        load_task(db, directory, SyntheticJudge())
    (directory / "starter.cpp").write_text("slow")
    assert load_task(db, directory, SyntheticJudge())


def test_imported_task_works_in_a_session(client, participant, db, files, monkeypatch):  # noqa: F811
    task_id = load_task(db, files(), SyntheticJudge())
    db.execute(text("UPDATE practice_study_sessions SET task_id = :id WHERE phase = 'initial'"), {"id": task_id})
    db.commit()
    for kind in participant.versions:
        grant(client, kind)
    assert client.post(INITIAL + "/start").is_success
    task = client.get(INITIAL + "/task").json()
    assert (task["title"], task["starter_code"]) == (CANARY, "starter") and "5 3" not in str(task)
    attempt_id = send(client, source="starter").json()["id"]
    result = worker.execute(SyntheticJudge(), worker.take_work())
    with worker.Session(worker.get_engine()) as session, session.begin():
        worker.judging.finish_attempt(session, UUID(attempt_id), result.status, result.visible_results,
                                      result.hidden_total, result.hidden_passed, result.diagnoses)
        study.close_if_passed(session, UUID(attempt_id))
    body = client.get(ATTEMPT + attempt_id).json()
    assert body["status"] == "wrong_answer"
    assert body["misconceptions"] == [{"code": "wrong_sign", "label": "ป้ายจำลอง"}]
    assert client.get(INITIAL).json()["state"] == "open"
