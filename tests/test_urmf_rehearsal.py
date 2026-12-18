import pytest
from pydantic import ValidationError

from scripts.plan_urmf_rehearsal import Manifest, rehearsal_plan


def manifest_data():
    return {
        "development": [{"id": "dev-case", "problem_id": "dev-problem"}],
        "profiles": ["profile-1", "profile-2", "profile-3", "profile-4"],
        "training_problem_ids": ["train-problem"],
        "validation_problem_ids": ["validation-problem"],
        "held_out": [{"id": f"final-{n}", "problem_id": "final-problem"} for n in range(50)],
    }


def test_rehearsal_schedules_every_cell_using_only_development_metadata():
    plan = rehearsal_plan(Manifest.model_validate(manifest_data()))
    assert plan["kind"] == "development_rehearsal"
    assert plan["session_count"] == 36
    assert plan["maximum_submissions"] == 180
    assert plan["scored_submission_cap"] == 5
    assert {row["case_id"] for row in plan["sessions"]} == {"dev-case"}
    assert {row["arm"] for row in plan["sessions"]} == {"A", "B", "C"}
    assert {row["repeat"] for row in plan["sessions"]} == {1, 2, 3}
    assert len({tuple(row.values()) for row in plan["sessions"]}) == len(plan["sessions"])


@pytest.mark.parametrize("split", ["training_problem_ids", "validation_problem_ids"])
def test_rehearsal_rejects_problem_overlap_even_when_case_ids_differ(split):
    data = manifest_data()
    data[split] = ["final-problem"]
    with pytest.raises(ValidationError, match="problem overlap"):
        Manifest.model_validate(data)


def test_rehearsal_rejects_duplicate_profiles_and_incomplete_held_out_metadata():
    data = manifest_data()
    profiles = data["profiles"]
    with pytest.raises(ValidationError, match="profile IDs must be unique"):
        Manifest.model_validate({**data, "profiles": [profiles[0]] * 4})
    with pytest.raises(ValidationError, match="exactly 50 cases"):
        Manifest.model_validate({**data, "held_out": data["held_out"][:-1]})
    with pytest.raises(ValidationError, match="case IDs must be unique"):
        Manifest.model_validate({**data, "development": [{"id": "final-0", "problem_id": "some-problem"}]})
