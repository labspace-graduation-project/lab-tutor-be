"""Check the approved files of the real study. Prints everything that is missing, and the values to put in approval.json.

python -m scripts.study_approval <study folder> <model folder>

The folder stays outside the repositories. See docs/study-day.md, "The real study".
"""
import sys
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
TASK_FILES = ("task.json", "reference.cpp", "starter.cpp")
UNFINISHED = ("[ระบุ", "[ทีมต้องยืนยัน", "ห้ามใช้กับผู้เข้าร่วมจริง", "ข้อความตัวอย่าง")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Notice(Strict):
    version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]
    sha256: Digest


class Notices(Strict):
    terms: Notice
    privacy: Notice
    research: Notice


class Task(Strict):
    folder: Text
    sha256: Digest


class Approval(Strict):
    approved_by: Text  # a role, such as "advisor"
    approved_on: date
    minutes: int = Field(ge=1, le=30)  # a hint must be asked for within 30 minutes of submitting
    model: Digest
    notices: Notices
    initial_task: Task
    follow_up_task: Task


def file_digest(path):
    return sha256(path.read_bytes()).hexdigest()


def task_digest(folder):
    return sha256("".join(file_digest(folder / name) for name in TASK_FILES).encode()).hexdigest()


def check(folder, model_folder):
    """Return the approval and every reason not to start."""
    try:
        approval = Approval.model_validate_json((folder / "approval.json").read_bytes().removeprefix(b"\xef\xbb\xbf"))
    except OSError:
        return None, [f"{folder / 'approval.json'} is missing"]
    except ValidationError as error:
        return None, [f"approval.json, {'.'.join(map(str, item['loc'])) or 'file'}: {item['msg']}" for item in error.errors()]

    problems = []

    def compare(name, digest, path, expected):
        try:
            if digest(path) != expected:
                problems.append(f"{name} is not the approved one")
                return False
            return True
        except OSError:
            problems.append(f"{name} is missing")
            return False

    if approval.approved_on > date.today():
        problems.append("approved_on is in the future")
    compare("The AI model (selection.json)", file_digest, model_folder / "selection.json", approval.model)
    for kind, notice in approval.notices:
        name = f"{kind}-{notice.version}.md"
        if notice.version == "demo":
            problems.append(f"{name} is the demo text")
        elif compare(name, file_digest, folder / "notices" / name, notice.sha256):
            content = (folder / "notices" / name).read_text("utf-8", errors="replace")
            if not content.strip():
                problems.append(f"{name} is empty")
            problems += [f"{name} still contains {mark}" for mark in UNFINISHED if mark in content]
    for name, task in (("initial_task", approval.initial_task), ("follow_up_task", approval.follow_up_task)):
        compare(name, task_digest, folder / task.folder, task.sha256)
    if approval.initial_task.sha256 == approval.follow_up_task.sha256:
        problems.append("Both rounds use the same task")
    return approval, problems


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder, model_folder = map(Path, sys.argv[1:])
    print("Values for approval.json. Copy them only for files the advisor approved:")
    for path in (model_folder / "selection.json", *sorted((folder / "notices").glob("*.md"))):
        print(f"  {path.name}: {file_digest(path) if path.is_file() else 'missing'}")
    for path in sorted(path.parent for path in folder.glob("**/task.json")):
        missing = [name for name in TASK_FILES if not (path / name).is_file()]
        print(f"  {path.relative_to(folder).as_posix()}: {'missing ' + ', '.join(missing) if missing else task_digest(path)}")
    problems = check(folder, model_folder)[1]
    print("\nNOT READY:\n  " + "\n  ".join(problems) if problems else "\nAll approved files are in place.")
    raise SystemExit(bool(problems))


if __name__ == "__main__":
    main()
