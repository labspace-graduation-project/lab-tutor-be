from subprocess import CompletedProcess

import pytest
from sqlalchemy import text

from app.integrations.judge0 import JudgeResult
from app.repositories import study
from app.seed_first_lab import seed_first_lab
from scripts.study_laptop import Database, practice_round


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


@pytest.mark.parametrize("broken", ["pg_dump", "pg_restore", None])
def test_only_a_complete_backup_replaces_the_old_one(tmp_path, monkeypatch, broken):
    database = Database(tmp_path, tmp_path, tmp_path)
    database.backup_file.write_text("old")

    def run(tool, *arguments):
        if tool == "pg_dump":
            arguments[arguments.index("-f") + 1].write_text("new")
        return CompletedProcess([], int(tool == broken))

    monkeypatch.setattr(database, "run", run)
    assert database.backup() is (broken is None)
    assert database.backup_file.read_text() == ("old" if broken else "new")
    assert not database.backup_file.with_suffix(".new").exists()  # half a copy may hold withdrawn data
