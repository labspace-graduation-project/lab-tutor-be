import json
import sys

import pytest
from pydantic import ValidationError

from scripts.check_training_manifest import Registry, main


@pytest.fixture
def registry():
    return {
        "splits": {"profiles": list("abcd"), "training_problem_ids": ["train"],
                   "validation_problem_ids": ["valid"],
                   "development": [{"id": "example", "problem_id": "dev"}]},
        "pilot_problem_ids": ["initial", "follow"],
        "records": [{"id": "row", "problem_id": "train", "language": "cpp", "origin": "project",
                     "source_ref": "draft", "rights_ref": "review", "privacy_review": "approved",
                     "quality_review": "approved", "student_data": False, "content_digest": "a" * 64}],
    }


@pytest.mark.parametrize("change", [
    {"student_data": True}, {"student_data": 0}, {"source_ref": " "}, {"rights_ref": ""}, {"language": "c"},
    {"privacy_review": "pending"}, {"quality_review": "pending"}, {"id": "example"},
    {"problem_id": "valid"}, {"source_code": "unexpected"},
])
def test_declined_training_records(registry, change):
    Registry.model_validate(registry)
    registry["records"][0].update(change)
    with pytest.raises(ValidationError):
        Registry.model_validate(registry)


def test_duplicate_content_and_pilot_overlap(registry):
    registry["records"].append({**registry["records"][0], "id": "other"})
    with pytest.raises(ValidationError, match="Duplicate content"):
        Registry.model_validate(registry)
    registry["records"].pop()
    registry["pilot_problem_ids"][1] = "dev"
    with pytest.raises(ValidationError, match="Pilot problem overlap"):
        Registry.model_validate(registry)


def test_cli_rejects_conflicting_declarations_without_printing_input(registry, tmp_path, monkeypatch, capsys):
    path = tmp_path / "registry.json"
    monkeypatch.setattr(sys, "argv", ["check_training_manifest", str(path)])
    raw = json.dumps(registry)
    path.write_text(raw)
    main()
    assert "1 records" in capsys.readouterr().out
    path.write_text(raw.replace('"student_data": false', '"student_data": true, "student_data": false'))
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    assert "draft" not in capsys.readouterr().err
