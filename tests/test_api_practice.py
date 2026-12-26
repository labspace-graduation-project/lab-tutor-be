from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.main import app


@pytest.fixture
def practice_data(db, problem_id, monkeypatch):
    monkeypatch.setitem(app.dependency_overrides, get_settings,
                        lambda: get_settings().model_copy(update={"practice_loop": True}))
    course_id = db.scalar(text("SELECT course_id FROM problems WHERE id = :pid"), {"pid": problem_id})
    skill = db.scalar(text("""
        INSERT INTO practice_skills (course_id, slug, name, position)
        VALUES (:course, 'range-sum', 'Range Sum', 1) RETURNING id
    """), {"course": course_id})
    db.execute(text("""
        INSERT INTO practice_skill_problems (skill_id, problem_id, role, position)
        VALUES (:skill, :problem, 'lab', 1)
    """), {"skill": skill, "problem": problem_id})
    items = db.scalars(text("""
        INSERT INTO practice_check_items (skill_id, position, kind, prompt, answer, explanation)
        VALUES (:skill, 1, 'predict_output', 'First', '3 4', 'Try a trace'),
               (:skill, 2, 'trace', 'Second', '7', 'Compare totals')
        RETURNING id
    """), {"skill": skill}).all()
    lesson = db.scalar(text("""
        INSERT INTO practice_lessons
            (skill_id, position, title, objective, body, exercise_prompt, exercise_answer, explanation)
        VALUES (:skill, 1, 'Boundaries', 'Review inclusive ranges', 'Example', 'Try it', 'private', 'Review the trace')
        RETURNING id
    """), {"skill": skill})
    db.commit()
    return course_id, skill, items, lesson


def test_authored_hints_ignore_pilot_and_preserve_quota(client, db, problem_id, make_user, practice_data, monkeypatch):
    from app.models.tutor import ProblemHint
    from app.repositories.tutor import last_slot

    monkeypatch.setattr(get_settings(), "qwen_cpp_pilot", True)
    cookies = {"lab_tutor_session": make_user("learner")}
    for level in range(1, 4):
        db.add(ProblemHint(problem_id=problem_id, level=level, hint=f"Hint {level}"))
    db.commit()
    url = f"/api/v1/problems/{problem_id}/hints"
    other = {"lab_tutor_session": make_user("other")}
    assert client.get(url, cookies=cookies).json() == []
    assert client.get("/api/v1/tutor/capabilities").json()["qwen_cpp_pilot"] is False
    assert client.post(url, cookies=cookies, json={"level": 2, "language": "c"}).status_code == 409
    for level, language in enumerate(["c", "cpp", "c"], 1):
        body = {"level": level, "language": language, "request_id": str(uuid4())}
        for _ in range(2):
            result = client.post(url, cookies=cookies, json=body)
            assert result.json() == {"level": level, "problem_id": problem_id, "hint": f"Hint {level}", "source": "authored"}
    db.execute(text("UPDATE problem_hints SET hint = 'Revised' WHERE problem_id = :pid"), {"pid": problem_id})
    db.commit()
    history = client.get(url, cookies=cookies).json()
    assert [hint["hint"] for hint in history] == ["Hint 1", "Hint 2", "Hint 3"]
    assert client.post(url, cookies=cookies, json=body).json() == history[-1]
    assert db.scalar(text("SELECT count(*) FROM hint_requests")) == 3
    assert client.get(url, cookies=other).json() == []
    assert client.post(url, cookies=other, json=body).status_code == 409
    owner = db.scalar(text("SELECT id FROM users WHERE google_subject='g-learner'"))
    assert last_slot(db, owner, problem_id) is None


def test_practice_off_by_default(client):
    assert client.get("/api/v1/tutor/capabilities").json()["practice"] is False
    assert client.get("/api/v1/courses/1/skills").status_code == 404


def test_checks_keep_first_grade_and_replay_original_result(client, make_user, practice_data):
    course, skill, items, _ = practice_data
    token = {"lab_tutor_session": make_user("first")}
    other_token = {"lab_tutor_session": make_user("second")}
    path = f"/api/v1/skills/{skill}/check"
    listed = client.get(f"/api/v1/courses/{course}/skills")
    assert listed.json()[0]["id"] == skill
    assert client.get(path).status_code == 401
    available = client.get(path, cookies=token)
    assert available.headers["Cache-Control"] == "no-store"
    assert set(available.json()["items"][0]) == {"id", "kind", "prompt", "code"}

    def submit(item, value, cookies=token, key=None):
        return client.post(f"{path}/answers", cookies=cookies,
                           json={"item_id": item, "answer": value, "request_id": key or str(uuid4())})

    key = str(uuid4())
    original = submit(items[0], " 3   4 ", key=key).json()
    assert original == {"correct": True, "explanation": "Try a trace", "recommend": None}
    assert submit(items[1], "7").json()["recommend"] == "lab"
    assert submit(items[0], " 3   4 ", key=key).json() == original
    assert submit(items[0], "9", key=key).status_code == 409
    assert submit(items[0], "9").json()["correct"] is True
    assert submit(items[0], "9", cookies=other_token, key=key).json()["correct"] is False
    assert submit(items[1], "7", cookies=other_token).json()["recommend"] == "lesson"
    assert submit(2_147_483_647, "7").status_code == 404


def test_check_limits_are_shared_by_attempts_and_allow_exact_replay(client, db, make_user, practice_data):
    _, skill, items, _ = practice_data
    token = {"lab_tutor_session": make_user("student")}
    path = f"/api/v1/skills/{skill}/check/answers"
    body = {"item_id": items[0], "answer": "3 4", "request_id": str(uuid4())}
    expected = client.post(path, cookies=token, json=body).json()
    db.execute(text("""
        INSERT INTO practice_activity_requests (user_id, request_id, activity, body_digest, result)
        SELECT users.id, gen_random_uuid(), 'check', '', '{}'::jsonb
        FROM users CROSS JOIN generate_series(1, 29) WHERE google_subject = 'g-student'
    """))
    db.commit()
    assert client.post(path, cookies=token, json=body).json() == expected
    throttled = client.post(path, cookies=token, json={**body, "request_id": str(uuid4())})
    assert throttled.status_code == 429
    assert throttled.headers["Retry-After"] == "60"


def test_lesson_publishes_prompt_and_records_retry_safely(client, db, make_user, problem_id, practice_data):
    _, skill, _, lesson = practice_data
    token = {"lab_tutor_session": make_user("student")}
    path = f"/api/v1/skills/{skill}/lesson"
    result = client.get(path, cookies=token)
    assert result.json()["lessons"][0]["exercise"] == {"prompt": "Try it"}
    assert "private" not in result.text
    body = {"lesson_id": lesson, "exercise_answer": "private", "request_id": str(uuid4())}
    assert client.post(f"{path}/complete", cookies=token, json=body, headers={"Origin": "https://example.org"}).status_code == 403
    for _ in range(2):
        response = client.post(f"{path}/complete", cookies=token, json=body)
        assert response.json() == {"correct": True, "explanation": "Review the trace"}
    assert db.scalar(text("SELECT count(*) FROM practice_lesson_completions")) == 1
    assert client.post(f"{path}/complete", cookies=token, json={**body, "exercise_answer": "changed"}).status_code == 409
    db.execute(text("UPDATE problems SET published = false WHERE id = :id"), {"id": problem_id})
    db.commit()
    assert client.get(path, cookies=token).status_code == 404
    assert client.post(f"{path}/complete", cookies=token, json=body).status_code == 404


def test_lesson_retry_is_scoped_to_owner_and_activity(client, make_user, practice_data):
    _, skill, items, lesson = practice_data
    path = f"/api/v1/skills/{skill}"
    owner = {"lab_tutor_session": make_user("owner")}
    other = {"lab_tutor_session": make_user("other")}
    key = str(uuid4())
    answer = {"lesson_id": lesson, "exercise_answer": "private", "request_id": key}
    assert client.post(path + "/lesson/complete", cookies=owner, json=answer).json()["correct"]
    wrong = {**answer, "exercise_answer": "guess"}
    result = client.post(path + "/lesson/complete", cookies=other, json=wrong)
    assert result.json()["correct"] is False
    assert "private" not in result.text
    check = {"item_id": items[0], "answer": "guess", "request_id": key}
    assert client.post(path + "/check/answers", cookies=owner, json=check).status_code == 409
