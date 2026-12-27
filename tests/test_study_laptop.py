from sqlalchemy import text

from app.integrations.judge0 import JudgeResult
from app.repositories import study
from app.seed_first_lab import seed_first_lab
from scripts.study_laptop import practice_round


class FakeJudge:
    def run_case(self, language, source, stdin, deadline, want_messages=False):
        numbers = [int(value) for value in stdin.split()[1:]]
        if "int i = 1" in source:
            numbers = numbers[:-1]
        return JudgeResult("accepted", str(sum(n for n in numbers if (n > 0) == ("x > 0" in source))).encode())


def test_every_start_makes_a_new_participant_with_the_same_two_tasks(db):
    seed_first_lab(db)
    db.commit()
    names = {practice_round(db, FakeJudge())[0] for _ in range(2)}
    assert len(names) == 2
    assert db.scalar(text("SELECT count(*) FROM practice_study_tasks")) == 2
    for uid in db.scalars(text("SELECT id FROM users WHERE username LIKE 'practice_%'")).all():
        assert study.session(db, uid, "initial").started_at is None and study.session(db, uid, "follow_up")
