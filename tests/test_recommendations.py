from datetime import datetime, timedelta

from app.repositories.progress import ProblemActivity
from app.services.progress import recommend

NOW = datetime(2026, 1, 1)


def problem(pid, difficulty="easy", topic_id=1, accepted=None, failed=None):
    return ProblemActivity(pid, 1, topic_id, f"topic{topic_id}", f"P{pid}", difficulty, 0, 0, accepted, failed)


def ids(result):
    return [p.problem_id for p, _ in result]


def test_no_history_orders_by_difficulty_and_caps_at_three():
    problems = [problem(1, "hard"), problem(2, "easy"), problem(3, "medium"), problem(4, "easy")]
    assert ids(recommend(problems)) == [2, 4, 3]


def test_solved_problems_are_never_recommended():
    assert ids(recommend([problem(1, accepted=NOW), problem(2)])) == [2]


def test_after_failure_prefers_same_topic_at_or_below_difficulty_then_revisit():
    problems = [
        problem(1, "medium", 1, failed=NOW),
        problem(2, "easy", 1),
        problem(3, "hard", 1),
        problem(4, "easy", 2),
    ]
    result = recommend(problems)
    assert ids(result) == [2, 1, 4]
    assert "ส่งคำตอบไม่ผ่าน" in result[0][1] and result[1][1].startswith("กลับไปลองข้อ P1")


def test_after_success_builds_on_same_topic_next_difficulty():
    problems = [
        problem(1, "easy", 1, accepted=NOW),
        problem(2, "easy", 1),
        problem(3, "medium", 1),
        problem(4, "easy", 2),
    ]
    result = recommend(problems)
    assert ids(result)[0] == 3
    assert result[0][1].startswith("ต่อยอด")


def test_latest_failure_wins_over_older_one():
    problems = [problem(1, failed=NOW - timedelta(days=1)), problem(2, topic_id=2, failed=NOW), problem(3, topic_id=2)]
    assert ids(recommend(problems))[0] == 3


def test_reason_names_difficulty_in_thai():
    problems = [problem(1, "easy"), problem(2, "medium"), problem(3, "hard")]
    reasons = [reason for _, reason in recommend(problems)]
    assert [word in reason for word, reason in zip(("ง่าย", "ปานกลาง", "ยาก"), reasons)] == [True] * 3
