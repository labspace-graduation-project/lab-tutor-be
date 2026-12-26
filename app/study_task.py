"""Import one private C++ study task as an unpublished problem after checking it on an isolated judge."""

import argparse
from hashlib import sha256
from pathlib import Path
from typing import Annotated
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field, StringConstraints, ValidationError
from requests import Session as HTTP
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_engine
from app.integrations.judge0 import Judge0
from app.practice_content import Content, Text, read_limited
from app.repositories import judging
from app.seed_first_lab import array_problems
from app.services.judging import judge_cases, normalize_output

MAX_TASK_CASES = 12  # keeps a slow program under the 90-second judging limit, so it cannot look like a judge failure
Code = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,39}$")]


class Example(Content):
    input: str
    expected_output: Annotated[str, Field(min_length=1)]


class HiddenTest(Example):
    wrong_outputs: dict[Code, Annotated[str, Field(min_length=1)]] = {}


class Task(Content):
    title: Annotated[Text, Field(max_length=200)]
    statement: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]
    constraints: Text
    mistakes: dict[Code, Annotated[Text, Field(max_length=120)]] = {}
    visible_examples: list[Example] = Field(min_length=1)
    hidden_tests: list[HiddenTest] = Field(min_length=1)

    def check(self):
        tests = self.visible_examples + self.hidden_tests
        if len(tests) > MAX_TASK_CASES or len({test.input for test in tests}) != len(tests):
            raise ValueError("Too many or repeated cases")
        used = {code for test in self.hidden_tests for code in test.wrong_outputs}
        if used != set(self.mistakes):
            raise ValueError("Each mistake needs a label and a hidden test")
        for test in self.hidden_tests:
            outputs = [test.expected_output, *test.wrong_outputs.values()]
            if len({normalize_output(output.encode()) for output in outputs}) != len(outputs):
                raise ValueError("Wrong outputs must differ from the answer and from each other")


def verify(judge, task, codes, reference, starter):
    visible = [(test.input, test.expected_output) for test in task.visible_examples]
    hidden = [(test.input, test.expected_output) for test in task.hidden_tests]
    if judge_cases(judge, "cpp", reference, visible, hidden).status != "accepted":
        raise ValueError("Reference program was not accepted")
    patterns = {index: {codes.index(code): output for code, output in test.wrong_outputs.items()}
                for index, test in enumerate(task.hidden_tests) if test.wrong_outputs}
    result = judge_cases(judge, "cpp", starter, visible, hidden, patterns=patterns)
    if result.status in ("accepted", "judging_error", "compile_error"):
        raise ValueError("Starter program must compile and fail")
    if codes and "detected" not in (result.diagnoses or {}).values():
        raise ValueError("Starter program does not show a labelled mistake")


def load_task(db: Session, directory: Path, judge: Judge0) -> UUID:
    raw = read_limited(directory / "task.json", 256_000)
    if b"\\u0000" in raw:
        raise ValueError("Invalid content size or character")
    task = Task.model_validate_json(raw)
    task.check()
    reference, starter = (read_limited(directory / name, judging.MAX_SOURCE_BYTES).decode("utf-8")
                          for name in ("reference.cpp", "starter.cpp"))
    digest = sha256("\0".join((task.model_dump_json(), reference, starter)).encode()).hexdigest()
    task_id = uuid5(NAMESPACE_URL, f"lab-tutor-study-task:{digest}")
    installed = text("SELECT 1 FROM practice_study_tasks WHERE id = :id")
    if db.scalar(installed, {"id": task_id}):
        return task_id
    db.rollback()  # no open transaction while the judge runs
    codes = sorted(task.mistakes)
    verify(judge, task, codes, reference, starter)

    db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:id, 0))"), {"id": str(task_id)})
    if db.scalar(installed, {"id": task_id}):
        db.rollback()
        return task_id
    home = db.execute(text("SELECT course_id, topic_id FROM problems WHERE title = :title AND published"),
                      {"title": array_problems()[-1].title}).one()
    pid = db.scalar(text("""
        INSERT INTO problems (course_id, topic_id, title, statement, constraints, difficulty,
                              starter_code_c, starter_code_cpp, published)
        VALUES (:course, :topic, :title, :statement, :constraints, 'easy', '', :starter, false) RETURNING id
    """), {"course": home.course_id, "topic": home.topic_id, "title": task.title, "statement": task.statement,
           "constraints": task.constraints, "starter": starter})
    db.execute(text("INSERT INTO practice_study_tasks (id, problem_id) VALUES (:id, :pid)"), {"id": task_id, "pid": pid})
    for position, test in enumerate(task.visible_examples, 1):
        db.execute(text("""
            INSERT INTO visible_examples (problem_id, position, input, expected_output)
            VALUES (:pid, :position, :input, :expected_output)
        """), {**test.model_dump(), "pid": pid, "position": position})
    mistakes = {}
    if codes:
        # Holds the labels only. Without a published lab, this skill is never listed.
        skill = db.scalar(text("""
            INSERT INTO practice_skills (course_id, slug, name, position)
            VALUES (:course, :slug, 'Study task', 100000 + :pid) RETURNING id
        """), {"course": home.course_id, "slug": f"study-{task_id}", "pid": pid})
        for priority, code in enumerate(codes, 1):
            mistakes[code] = db.scalar(text("""
                INSERT INTO practice_mistake_types (skill_id, code, label, priority)
                VALUES (:skill, :code, :label, :priority) RETURNING id
            """), {"skill": skill, "code": code, "label": task.mistakes[code], "priority": priority})
    for position, test in enumerate(task.hidden_tests, 1):
        test_id = db.scalar(text("""
            INSERT INTO hidden_tests (problem_id, position, input, expected_output)
            VALUES (:pid, :position, :input, :expected) RETURNING id
        """), {"pid": pid, "position": position, "input": test.input, "expected": test.expected_output})
        for code, output in test.wrong_outputs.items():
            db.execute(text("""
                INSERT INTO practice_diagnostic_patterns (hidden_test_id, mistake_type_id, output)
                VALUES (:test, :mistake, :output)
            """), {"test": test_id, "mistake": mistakes[code], "output": output})
    db.commit()
    return task_id


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    settings = get_settings()
    if not settings.judge0_base_url or settings.judge0_base_url.host == "ce.judge0.com":
        parser.error("Configure an approved private Judge0 instance")
    with HTTP() as http, Session(get_engine()) as db:
        try:
            print(load_task(db, args.directory, Judge0(http, settings)))
        except (OSError, ValueError, ValidationError):
            parser.error("Task rejected. Check the private files and judge configuration.")


if __name__ == "__main__":
    main()
