"""Import the private Range Sum pack after isolated reference and mutation checks."""

import argparse
from pathlib import Path
from hashlib import sha256
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError
from requests import Session as HTTP
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_engine
from app.integrations.judge0 import Judge0
from app.repositories import judging, platform_catalog, tutor
from app.seed_first_lab import array_problems
from app.services.judging import judge_cases


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Answer = Annotated[Text, Field(max_length=200)]
CODES = ("right_end_excluded", "left_end_excluded")


class Content(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Question(Content):
    prompt: Text
    answer: Answer
    explanation: Text


class Lesson(Question):
    title: Answer
    objective: Text
    example: Text
    body: Text


class Probe(Content):
    values: list[Annotated[int, Field(ge=-10**9, le=10**9)]] = Field(min_length=2, max_length=1000)
    left: int
    right: int

    def case(self):
        if not 0 <= self.left < self.right < len(self.values):
            raise ValueError("Invalid diagnostic range")
        total = sum(self.values[self.left:self.right + 1])
        outputs = [total - self.values[index] for index in (self.right, self.left)]
        if len({total, *outputs}) != 3:
            raise ValueError("Diagnostic outputs must distinguish both boundaries")
        data = f"{len(self.values)}\n{' '.join(map(str, self.values))}\n1\n{self.left} {self.right}\n"
        return data, str(total), list(map(str, outputs))


class Pack(Content):
    checks: list[Question] = Field(min_length=2, max_length=3)
    lessons: list[Lesson] = Field(min_length=1, max_length=12)
    labels: list[Annotated[Text, Field(max_length=120)]] = Field(min_length=2, max_length=2)
    probes: list[Probe] = Field(min_length=1, max_length=18)


def read_limited(path, limit):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit or b"\x00" in data or not data.strip():
        raise ValueError("Invalid content size or character")
    return data


def verify_programs(directory, judge, visible, hidden, probes):
    names = ["reference", *(f"{code}-{variant}" for code in CODES for variant in (1, 2))]
    programs = {
        (name, language): read_limited(directory / f"{name}.{language}", judging.MAX_SOURCE_BYTES).decode("utf-8")
        for name in names for language in ("c", "cpp")
    }
    for language in ("c", "cpp"):
        reference = programs["reference", language]
        suite = hidden + [(data, expected) for data, expected, _ in probes]
        if judge_cases(judge, language, reference, visible, suite).status != "accepted":
            raise ValueError("Reference verification failed")
        for index, code in enumerate(CODES):
            for variant in (1, 2):
                source = programs[f"{code}-{variant}", language]
                cases = [(data, outputs[index]) for data, _, outputs in probes]
                if judge_cases(judge, language, source, cases, []).status != "accepted":
                    raise ValueError("Diagnostic verification failed")


def load_pack(db: Session, directory: Path, judge: Judge0):
    raw = read_limited(directory / "range-sum.json", 256_000)
    if b"\\u0000" in raw:
        raise ValueError("Invalid content size or character")
    pack = Pack.model_validate_json(raw)
    if len(set(pack.labels)) != len(pack.labels):
        raise ValueError("Duplicate diagnostic label")
    probes = [probe.case() for probe in pack.probes]
    if len({case[0] for case in probes}) != len(probes):
        raise ValueError("Duplicate diagnostic input")
    problem = db.execute(text("""
        SELECT id, course_id FROM problems WHERE title = :title AND published
    """), {"title": array_problems()[-1].title}).mappings().one()
    pid = problem["id"]
    if not platform_catalog.get_problem(db, pid) or not all(
        tutor.authored_hint(db, pid, level) for level in range(1, 4)
    ):
        raise ValueError("A published lab with three prepared hints is required")
    digest = sha256(pack.model_dump_json().encode()).hexdigest()
    installed = db.execute(text("""
        SELECT content_digest FROM practice_skills WHERE course_id = :course AND slug = 'range-sum'
    """), {"course": problem["course_id"]}).first()
    if installed:
        if installed.content_digest != digest:
            raise ValueError("Existing pack differs. Review before replacing student activities")
        return
    visible = [tuple(row) for row in judging.load_visible_cases(db, pid)]
    hidden = [tuple(row) for row in judging.load_hidden_cases(db, pid)]
    if len(visible) + len(hidden) + len(probes) > judging.MAX_CASES:
        raise ValueError("Too many cases")
    if {case[0] for case in probes}.intersection(data for data, _ in visible + hidden):
        raise ValueError("Diagnostic input already exists")
    db.rollback()
    verify_programs(directory, judge, visible, hidden, probes)
    db.execute(text("SELECT pg_advisory_xact_lock(:pid)"), {"pid": pid})
    if not platform_catalog.get_problem(db, pid):
        raise ValueError("Lab no longer published")
    skill = db.scalar(text("""
        INSERT INTO practice_skills(course_id, slug, name, position, content_digest)
        VALUES (:course, 'range-sum', :name, 1, :digest)
        ON CONFLICT (course_id, slug) DO NOTHING RETURNING id
    """), {"course": problem["course_id"], "name": array_problems()[-1].title, "digest": digest})
    if skill is None:
        installed_digest = db.scalar(text("""
            SELECT content_digest FROM practice_skills WHERE course_id=:course AND slug='range-sum'
        """), {"course": problem["course_id"]})
        db.rollback()
        if installed_digest == digest:
            return
        raise ValueError("Existing pack differs. Review before replacing student activities")
    db.execute(text("""
        INSERT INTO practice_skill_problems(skill_id, problem_id, role, position)
        VALUES (:skill, :pid, 'lab', 1)
    """), {"skill": skill, "pid": pid})
    for position, check in enumerate(pack.checks, 1):
        db.execute(text("""
            INSERT INTO practice_check_items(skill_id, position, kind, prompt, answer, explanation)
            VALUES (:skill, :position, 'trace', :prompt, :answer, :explanation)
        """), {**check.model_dump(), "skill": skill, "position": position})
    mistakes = []
    for priority, (code, label) in enumerate(zip(CODES, pack.labels), 1):
        mistakes.append(db.scalar(text("""
            INSERT INTO practice_mistake_types(skill_id, code, label, priority)
            VALUES (:skill, :code, :label, :priority) RETURNING id
        """), {"skill": skill, "code": code, "label": label, "priority": priority}))
    for position, lesson in enumerate(pack.lessons, 1):
        for mistake in [None, *mistakes]:
            db.execute(text("""
                INSERT INTO practice_lessons(skill_id, mistake_type_id, position, title, objective,
                    body, exercise_prompt, exercise_answer, explanation)
                VALUES (:skill, :mistake, :position, :title, :objective, :body, :prompt, :answer, :explanation)
            """), {**lesson.model_dump(), "skill": skill, "mistake": mistake,
                   "position": position, "body": lesson.body + "\n\n" + lesson.example})
    for position, (data, expected, outputs) in enumerate(probes, 10001):
        test_id = db.scalar(text("""
            INSERT INTO hidden_tests(problem_id, position, input, expected_output)
            VALUES (:pid, :position, :data, :expected) RETURNING id
        """), {"pid": pid, "position": position, "data": data, "expected": expected})
        for mistake, output in zip(mistakes, outputs):
            db.execute(text("""
                INSERT INTO practice_diagnostic_patterns(hidden_test_id, mistake_type_id, output)
                VALUES (:test, :mistake, :output)
            """), {"test": test_id, "mistake": mistake, "output": output})
    db.commit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    settings = get_settings()
    if not settings.judge0_base_url or settings.judge0_base_url.host == "ce.judge0.com":
        parser.error("Configure an approved private Judge0 instance")
    with HTTP() as http, Session(get_engine()) as db:
        try:
            load_pack(db, args.directory, Judge0(http, settings))
        except (OSError, ValueError, ValidationError):
            parser.error("Content rejected. Check the private pack and judge configuration.")


if __name__ == "__main__":
    main()
