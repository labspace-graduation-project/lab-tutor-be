import json

import pytest
from sqlalchemy import text

from app.integrations.judge0 import JudgeResult
from app.practice_content import CODES, load_pack
from app.seed_first_lab import seed_first_lab


class SyntheticJudge:
    def run_case(self, language, source, stdin, deadline, want_messages):
        lines = stdin.splitlines()
        values = list(map(int, lines[1].split()))
        outputs = []
        for query in lines[3:]:
            left, right = map(int, query.split())
            if source.startswith("left"):
                left += 1
            if source.startswith("right"):
                right -= 1
            outputs.append(str(sum(values[left:right + 1])))
        return JudgeResult("accepted", "\n".join(outputs).encode())


@pytest.fixture
def pack(db, tmp_path):
    seed_first_lab(db)
    db.commit()
    question = {"prompt": "Example", "answer": "x", "explanation": "Trace again"}
    data = {
        "checks": [question, {**question, "prompt": "Another"}],
        "lessons": [{**question, "title": "Title", "objective": "Goal", "example": "Demo", "body": "Body"}],
        "labels": ["right", "left"],
        "probes": [{"values": [1, 2, 3], "left": 0, "right": 2}],
    }
    path = tmp_path / "range-sum.json"
    path.write_text(json.dumps(data))
    for language in ("c", "cpp"):
        for program in ["reference", *(f"{code}-{n}" for code in CODES for n in (1, 2))]:
            (tmp_path / f"{program}.{language}").write_text(program)
    return path, data


def test_private_pack_validation_and_retry(db, tmp_path, pack):
    path, data = pack
    bad = tmp_path / "right_end_excluded-2.cpp"
    bad.write_text("left")
    with pytest.raises(ValueError, match="verification failed"):
        load_pack(db, tmp_path, SyntheticJudge())
    assert db.scalar(text("SELECT count(*) FROM practice_skills")) == 0
    bad.write_text("right")
    for _ in range(2):
        load_pack(db, tmp_path, SyntheticJudge())
    assert db.scalar(text("SELECT count(*) FROM practice_check_items")) == 2
    assert db.scalar(text("SELECT count(*) FROM practice_diagnostic_patterns")) == 2
    path.write_text(json.dumps({**data, "labels": ["a", "b"]}))
    with pytest.raises(ValueError, match="differs"):
        load_pack(db, tmp_path, SyntheticJudge())


@pytest.mark.parametrize("bad", [b" ", b"a\x00b", b"x" * 32769, b"\xff"],
                         ids=["blank", "nul", "oversized", "invalid-utf8"])
def test_invalid_last_program_fails_before_dispatch(db, tmp_path, pack, bad):
    (tmp_path / "left_end_excluded-2.cpp").write_bytes(bad)
    with pytest.raises(ValueError):
        load_pack(db, tmp_path, None)
    assert db.scalar(text("SELECT count(*) FROM practice_skills")) == 0


def test_duplicate_labels_rejected_before_dispatch(db, tmp_path, pack):
    path, data = pack
    path.write_text(json.dumps({**data, "labels": ["same", " same "]}))
    with pytest.raises(ValueError, match="Duplicate diagnostic label"):
        load_pack(db, tmp_path, None)


def test_concurrent_identical_install_is_a_noop(db, tmp_path, pack, monkeypatch):
    from sqlalchemy.orm import Session
    from app import practice_content

    verify = practice_content.verify_programs

    def install_between_verification_and_write(*args):
        verify(*args)
        monkeypatch.setattr(practice_content, "verify_programs", verify)
        with Session(db.get_bind()) as competitor:
            load_pack(competitor, tmp_path, SyntheticJudge())

    monkeypatch.setattr(practice_content, "verify_programs", install_between_verification_and_write)
    load_pack(db, tmp_path, SyntheticJudge())
    assert db.scalar(text("SELECT count(*) FROM practice_skills")) == 1
    assert db.scalar(text("SELECT count(*) FROM practice_diagnostic_patterns")) == 2
