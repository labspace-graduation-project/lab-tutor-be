from subprocess import CompletedProcess

import pytest
from sqlalchemy import text

from app.integrations.judge0 import JudgeResult
from app.models.auth import User
from app.repositories import study
from app.seed_first_lab import seed_first_lab
from scripts import study_laptop
from scripts.study_laptop import Database, practice_round, real_participant, refuse_other_data, reset_password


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
    database = Database(tmp_path, tmp_path, tmp_path / "backup.dump")
    database.backup_file.write_text("old")

    def run(tool, *arguments):
        if tool == "pg_dump":
            arguments[arguments.index("-f") + 1].write_text("new")
        return CompletedProcess([], int(tool == broken))

    monkeypatch.setattr(database, "run", run)
    assert database.backup() is (broken is None)
    assert database.backup_file.read_text() == ("old" if broken else "new")
    assert not database.backup_file.with_suffix(".new").exists()  # half a copy may hold withdrawn data


def answer(monkeypatch, *lines):
    replies = iter(lines)
    monkeypatch.setattr("builtins.input", lambda prompt: next(replies))


def test_real_accounts_need_the_adult_check_and_an_existing_one_is_kept(db, monkeypatch, capsys):
    seed_first_lab(db)
    db.commit()
    practice_round(db, FakeJudge())
    tasks = db.scalars(text("SELECT id FROM practice_study_tasks ORDER BY id")).all()
    people = text("SELECT username FROM users WHERE username LIKE 'person\\_%'")
    answer(monkeypatch, "NEW", "yes", "")
    assert real_participant(db, tasks) is None and not db.scalars(people).all()
    answer(monkeypatch, "maybe", "new", "adult")
    name, password = real_participant(db, tasks)
    shown = capsys.readouterr().out  # before the remaining start steps, which can still fail
    assert name in shown and password in shown
    assert db.scalars(people).all() == [name]
    uid, before = db.execute(text("SELECT id, password_hash FROM users WHERE username = :n"), {"n": name}).one()
    assert study.session(db, uid, "initial") and password not in before
    answer(monkeypatch, "RESET", "nobody", "RESET", name)
    again = real_participant(db, tasks)
    assert again[0] == name and again[1] != password
    assert again[1] in capsys.readouterr().out
    assert db.scalar(text("SELECT password_hash FROM users WHERE id = :u"), {"u": uid}) != before


def test_password_reset_is_for_participants_only(db):
    db.add(User(username="teacher", password_hash="unchanged", email="teacher@example.com",
                email_verified_at=text("now()"), display_name="teacher"))
    db.commit()
    assert reset_password(db, "teacher") is None
    assert db.scalar(text("SELECT password_hash FROM users")) == "unchanged"


def test_practice_and_real_data_never_mix():
    practice, real = ("practice_1", "initial", 1), ("person_1", "initial", 1)
    refuse_other_data(True, [])
    refuse_other_data(True, [real, ("person_1", "follow_up", 2)], [1, 2])
    refuse_other_data(False, [practice])
    for wrong in ((True, [real, practice]), (False, [practice, real]), (True, [real], [2, 1])):
        with pytest.raises(SystemExit):
            refuse_other_data(*wrong)


def test_real_study_stops_before_starting_anything(tmp_path, monkeypatch):
    monkeypatch.setattr(study_laptop, "port_open", lambda port: pytest.fail("went past the approval check"))
    folder = str(tmp_path)
    monkeypatch.setattr("sys.argv", ["study_laptop.py", "--study", folder, *(part for name in (
        "website", "data", "backup", "model", "model-python", "model-cache", "postgres") for part in (f"--{name}", folder))])
    with pytest.raises(SystemExit, match="(?s)approval.json is missing.*same drive"):
        study_laptop.main()
