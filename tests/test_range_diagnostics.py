import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.integrations.judge0 import JudgeResult
from app.repositories import judging
from app.services.judging import judge_cases
from app.worker import execute, take_work


class Judge:
    def __init__(self, *outputs):
        self.outputs = iter(outputs)

    def run_case(self, *args, **kwargs):
        return next(self.outputs)


@pytest.mark.parametrize("second,expected", [
    (JudgeResult("accepted", b"wrong"), "detected"),
    (JudgeResult("accepted", b"pass"), "inconclusive"),
    (JudgeResult("time_limit"), "inconclusive"),
    (JudgeResult("judging_error"), "inconclusive"),
])
def test_all_marked_cases_must_agree(second, expected):
    result = judge_cases(
        Judge(JudgeResult("accepted", b"ok"), JudgeResult("accepted", b"wrong"), second),
        "cpp", "synthetic", [("visible", "ok")], [("a", "pass"), ("b", "pass")],
        patterns={0: {1: "wrong"}, 1: {1: "wrong"}},
    )
    assert result.diagnoses == {1: expected}


@pytest.mark.parametrize("language", ["c", "cpp"])
def test_only_safe_detections_on_owner_submission(client, db, problem_id, make_user, monkeypatch, language):
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    token = make_user("student")
    other = {"lab_tutor_session": make_user("other")}
    db.execute(text("""
        INSERT INTO practice_skills(course_id, slug, name, position)
        SELECT course_id, 'range-sum', 'Sum', 1 FROM problems WHERE id=:pid
    """), {"pid": problem_id})
    db.execute(text("""
        INSERT INTO practice_skill_problems SELECT id, :pid, 'lab', 1 FROM practice_skills
    """), {"pid": problem_id})
    db.execute(text("""
        INSERT INTO practice_mistake_types(skill_id, code, label, priority)
        SELECT id, 'left_end_excluded', 'Left', 1 FROM practice_skills
    """))
    db.execute(text("""
        INSERT INTO practice_diagnostic_patterns SELECT h.id, m.id, 'private-pattern'
        FROM hidden_tests h CROSS JOIN practice_mistake_types m
    """))
    db.commit()
    cookies = {"lab_tutor_session": token}
    for route in ("runs", "submissions"):
        response = client.post("/api/v1/" + route, cookies=cookies,
                               json={"problem_id": problem_id, "language": language, "source_code": "synthetic"})
        work = take_work()
        result = execute(Judge(JudgeResult("accepted", b"3"), JudgeResult("accepted", b"private-pattern")), work)
        judging.finish_attempt(db, work.id, result.status, result.visible_results,
                               result.hidden_total, result.hidden_passed, result.diagnoses)
        db.commit()
        data = client.get(response.headers["Location"], cookies=cookies)
        assert client.get(response.headers["Location"], cookies=other).status_code == 404
        assert "SECRET-IN" not in data.text and "SECRET-OUT" not in data.text
        assert "private-pattern" not in data.text
        labels = data.json()["diagnostics"]
        if route == "runs":
            assert not labels and result.hidden_total is None
            assert db.scalar(text("SELECT count(*) FROM practice_mistake_detections")) == 0
        else:
            assert set(labels[0]) == {"skill_id", "code", "label", "lesson_available"}
            assert labels[0]["code"] == "left_end_excluded"
            assert labels[0]["lesson_available"] is False
            monkeypatch.setattr(get_settings(), "practice_loop", False)
            assert not client.get(response.headers["Location"], cookies=cookies).json()["diagnostics"]
