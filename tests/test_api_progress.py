from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.models.catalog import Course, Problem, Topic
from app.models.judging import Attempt
from app.models.tutor import HintRequest

COOKIE = "lab_tutor_session"


@pytest.fixture
def lab(db, problem_id):
    """Extend the base fixture: problem_id is easy/Arrays; add a medium Arrays and an easy Sorting problem."""
    base = db.get(Problem, problem_id)
    sorting = Topic(course_id=base.course_id, name="Sorting")
    db.add(sorting)
    db.flush()

    def add(topic_id, title, difficulty):
        p = Problem(
            course_id=base.course_id, topic_id=topic_id, title=title, statement="s", constraints="c",
            difficulty=difficulty, starter_code_c="c", starter_code_cpp="cpp", published=True,
        )
        db.add(p)
        db.flush()
        return p.id

    ids = {"easy": problem_id, "medium": add(base.topic_id, "Medium", "medium"), "sort": add(sorting.id, "Sort", "easy")}
    ids["course"] = base.course_id
    db.flush()
    db.execute(text("SELECT platform_import_missing_dsa_catalog()"))  # the catalog only serves problems present in v2
    db.commit()
    return ids


def user_id_of(client, token):
    return client.get("/api/v1/me", cookies={COOKIE: token}).json()["id"]


def attempt(db, user_id, problem_id, status, kind="submission", age=0):
    now = datetime.now(timezone.utc)
    db.add(Attempt(
        id=uuid4(), user_id=user_id, problem_id=problem_id, kind=kind, language="c", source_code=None,
        status=status, deadline_at=now + timedelta(minutes=5), created_at=now - timedelta(minutes=age),
    ))
    db.commit()


def get(client, path, token):
    return client.get(path, cookies={COOKIE: token})


@pytest.mark.parametrize("path", ["/api/v1/me/submissions", "/api/v1/me/progress", "/api/v1/me/recommendations"])
def test_progress_routes_require_sign_in(client, path):
    assert client.get(path).status_code == 401


def test_history_is_owner_scoped_newest_first_and_paginated(client, lab, make_user, db):
    me, other = make_user("me"), make_user("other")
    uid, other_uid = user_id_of(client, me), user_id_of(client, other)
    attempt(db, uid, lab["easy"], "wrong_answer", age=5)
    attempt(db, uid, lab["easy"], "accepted", age=1)
    attempt(db, other_uid, lab["easy"], "accepted")
    rows = get(client, "/api/v1/me/submissions", me).json()
    assert [r["status"] for r in rows] == ["accepted", "wrong_answer"]
    assert len(get(client, "/api/v1/me/submissions?limit=1&offset=1", me).json()) == 1
    assert get(client, "/api/v1/me/submissions?limit=101", me).status_code == 422
    assert "source_code" not in rows[0]


def test_progress_counts_only_accepted_full_submissions_as_solved(client, lab, make_user, db):
    token = make_user("me")
    uid = user_id_of(client, token)
    attempt(db, uid, lab["easy"], "accepted", kind="run")
    assert get(client, "/api/v1/me/progress", token).json()["solved_problem_ids"] == []

    attempt(db, uid, lab["easy"], "accepted")
    attempt(db, uid, lab["medium"], "wrong_answer")
    db.add(HintRequest(user_id=uid, problem_id=lab["medium"], level=1))
    db.commit()
    body = get(client, "/api/v1/me/progress", token).json()
    assert body["total_problems"] == 3
    assert body["solved_problem_ids"] == [lab["easy"]]
    assert body["submissions"] == 2 and body["hint_requests"] == 1
    arrays = next(t for t in body["topics"] if t["topic"] == "Arrays")
    assert (arrays["total_problems"], arrays["solved_problems"], arrays["hint_requests"]) == (2, 1, 1)


def test_progress_ignores_other_users_activity(client, lab, make_user, db):
    me, other = make_user("me"), make_user("other")
    attempt(db, user_id_of(client, other), lab["easy"], "accepted")
    body = get(client, "/api/v1/me/progress", me).json()
    assert body["submissions"] == 0 and body["solved_problem_ids"] == []


def test_course_filter_and_unknown_or_unpublished_course(client, lab, make_user, db):
    token = make_user("me")
    ok = get(client, f"/api/v1/me/progress?course_id={lab['course']}", token)
    assert ok.status_code == 200 and ok.json()["total_problems"] == 3
    assert get(client, "/api/v1/me/progress?course_id=999", token).status_code == 404
    db.get(Course, lab["course"]).published = False
    db.commit()
    assert get(client, f"/api/v1/me/recommendations?course_id={lab['course']}", token).status_code == 404
    assert get(client, "/api/v1/me/progress", token).json()["total_problems"] == 0


def test_recommendations_after_failure_revisit_same_topic_with_reason(client, lab, make_user, db):
    token = make_user("me")
    attempt(db, user_id_of(client, token), lab["medium"], "wrong_answer")
    recs = get(client, "/api/v1/me/recommendations", token).json()
    assert recs[0]["problem_id"] == lab["easy"]  # same topic, lower difficulty first
    assert all(r["reason"] for r in recs) and len(recs) <= 3
    assert any(r["problem_id"] == lab["medium"] and r["reason"].startswith("กลับไปลองข้อ") for r in recs)


def test_recommendations_skip_solved_problems(client, lab, make_user, db):
    token = make_user("me")
    attempt(db, user_id_of(client, token), lab["easy"], "accepted")
    ids = [r["problem_id"] for r in get(client, "/api/v1/me/recommendations", token).json()]
    assert lab["easy"] not in ids and lab["medium"] == ids[0]


@pytest.mark.parametrize("language", ["c", "cpp"])
@pytest.mark.parametrize("failure", ["compile_error", "runtime_error", "time_limit", "wrong_answer"])
def test_worker_verdict_to_progress_and_recommendations(client, lab, make_user, db, language, failure):
    from app.integrations.judge0 import JudgeResult
    from app.repositories import judging
    from app.worker import execute, take_work

    client.cookies.set(COOKIE, make_user("demo"))
    problem = lab["easy"]

    class SyntheticJudge:
        def run_case(self, language, source, stdin, deadline, want_messages):
            if source == "correct":
                return JudgeResult("accepted", b"3" if stdin == "1 2" else b"SECRET-OUT")
            if failure == "wrong_answer":
                return JudgeResult("accepted", b"0")
            if failure == "compile_error" and want_messages:
                return JudgeResult(failure, compile_output=b"/tmp/build dir/main.cpp:2: error")
            return JudgeResult(failure)

    def submit(route, source):
        created = client.post("/api/v1/" + route, json={
            "problem_id": problem, "language": language, "source_code": source,
        })
        assert created.status_code == 202
        work = take_work()
        result = execute(SyntheticJudge(), work)
        judging.finish_attempt(db, work.id, result.status, result.visible_results,
                               result.hidden_total, result.hidden_passed)
        db.commit()
        response = client.get(created.headers["Location"])
        assert response.status_code == 200 and "SECRET" not in response.text
        return response.json()

    failed = submit("submissions", "broken")
    assert failed["status"] == failure
    if failure == "compile_error":
        assert failed["compile_output"] == "main.cpp:2: error"
    assert submit("runs", "correct")["status"] == "accepted"
    assert client.get("/api/v1/me/progress").json()["solved_problem_ids"] == []
    before = client.get("/api/v1/me/recommendations").json()
    assert any(item["problem_id"] == problem for item in before)
    assert submit("submissions", "correct")["status"] == "accepted"
    assert client.get("/api/v1/me/progress").json()["solved_problem_ids"] == [problem]
    after = client.get("/api/v1/me/recommendations").json()
    assert after[0]["problem_id"] == lab["medium"]
    assert all(item["problem_id"] != problem and item["reason"] for item in after)
