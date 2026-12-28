"""Every reason the real study must refuse to start. Synthetic files only."""
import json
from datetime import date, timedelta

import pytest

from scripts.study_approval import TASK_FILES, check, file_digest, task_digest


@pytest.fixture
def study(tmp_path):
    folder, model = tmp_path / "study", tmp_path / "model"
    (folder / "notices").mkdir(parents=True)
    model.mkdir()
    (model / "selection.json").write_text("{}")
    for kind in ("terms", "privacy", "research"):
        (folder / "notices" / f"{kind}-1.md").write_text(f"ข้อความ {kind}", "utf-8")
    for name in ("one", "two"):
        (folder / name).mkdir()
        for file in TASK_FILES:
            (folder / name / file).write_text(name + file)
    approval = {
        "approved_by": "advisor", "approved_on": str(date.today()), "minutes": 30,
        "model": file_digest(model / "selection.json"),
        "notices": {kind: {"version": "1", "sha256": file_digest(folder / "notices" / f"{kind}-1.md")}
                    for kind in ("terms", "privacy", "research")},
        "initial_task": {"folder": "one", "sha256": task_digest(folder / "one")},
        "follow_up_task": {"folder": "two", "sha256": task_digest(folder / "two")},
    }

    def problems(**changes):
        (folder / "approval.json").write_text(json.dumps({**approval, **changes}), "utf-8-sig")  # as PowerShell writes it
        return " | ".join(check(folder, model)[1])
    return folder, model, approval, problems


def test_approved_files_pass(study):
    assert study[3]() == ""


def test_missing_or_incomplete_record_is_refused(study):
    folder, model, approval, problems = study
    assert "approval.json is missing" in check(folder, model)[1][0]
    assert "approved_by" in problems(approved_by=" ")
    assert "minutes" in problems(minutes=31)
    assert "future" in problems(approved_on=str(date.today() + timedelta(days=1)))
    assert "same task" in problems(follow_up_task=approval["initial_task"])
    (folder / "approval.json").write_text("{")
    assert check(folder, model)[1]


def test_changed_or_missing_files_are_all_listed(study):
    folder, model, _, problems = study
    (folder / "notices/terms-1.md").write_text("changed later")
    (folder / "one/starter.cpp").write_text("changed later")
    (folder / "two/task.json").unlink()
    (model / "selection.json").write_text("another model")
    found = problems()
    for reason in ("terms-1.md is not", "initial_task is not", "follow_up_task is missing", "selection.json) is not"):
        assert reason in found


@pytest.mark.parametrize("text", ["ติดต่อ [ระบุ: ชื่อ]", "[ทีมต้องยืนยัน]", "**ห้ามใช้กับผู้เข้าร่วมจริง**", "ข้อความตัวอย่าง", " \n"])
def test_unfinished_text_is_refused_even_with_the_right_digest(study, text):
    folder, _, approval, problems = study
    path = folder / "notices/privacy-1.md"
    path.write_text(text, "utf-8")
    assert "privacy-1.md" in problems(notices={**approval["notices"], "privacy": {"version": "1", "sha256": file_digest(path)}})


def test_demo_version_is_refused(study):
    folder, _, approval, problems = study
    path = folder / "notices/terms-demo.md"
    path.write_text("ข้อความ", "utf-8")
    assert "demo text" in problems(notices={**approval["notices"], "terms": {"version": "demo", "sha256": file_digest(path)}})
