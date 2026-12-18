"""Validate study split metadata and plan an offline run on development cases."""

import argparse
from itertools import combinations, product
import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator


ARMS = ("A", "B", "C")
REPEATS = 3
SCORED_SUBMISSION_CAP = 5
Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    problem_id: Identifier


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    development: list[Case] = Field(min_length=1)
    profiles: list[Identifier] = Field(min_length=4, max_length=4)
    training_problem_ids: set[Identifier] = Field(default_factory=set)
    validation_problem_ids: set[Identifier] = Field(default_factory=set)
    held_out: list[Case] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_splits(self) -> "Manifest":
        if len(set(self.profiles)) != len(self.profiles):
            raise ValueError("profile IDs must be unique")
        if self.held_out and len(self.held_out) != 50:
            raise ValueError("held-out metadata must describe exactly 50 cases")
        case_ids = [case.id for case in (*self.development, *self.held_out)]
        if len(set(case_ids)) != len(case_ids):
            raise ValueError("case IDs must be unique")
        splits = {
            "development": {case.problem_id for case in self.development},
            "training": self.training_problem_ids,
            "validation": self.validation_problem_ids,
            "held-out": {case.problem_id for case in self.held_out},
        }
        for (left, left_ids), (right, right_ids) in combinations(splits.items(), 2):
            if left_ids & right_ids:
                raise ValueError(f"problem overlap between {left} and {right}")
        return self


def rehearsal_plan(manifest: Manifest) -> dict:
    sessions = [
        {"case_id": case.id, "profile_id": profile, "repeat": repeat, "arm": arm}
        for case, profile, repeat, arm in product(
            manifest.development, manifest.profiles, range(1, REPEATS + 1), ARMS
        )
    ]
    return {
        "kind": "development_rehearsal",
        "scored_submission_cap": SCORED_SUBMISSION_CAP,
        "session_count": len(sessions),
        "maximum_submissions": len(sessions) * SCORED_SUBMISSION_CAP,
        "sessions": sessions,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="Local JSON manifest containing IDs only")
    args = parser.parse_args()
    try:
        manifest = Manifest.model_validate_json(args.manifest.read_bytes())
    except OSError as error:
        parser.error(str(error))
    except ValidationError as error:
        parser.error(error.json(include_input=False, include_context=False, include_url=False))
    print(json.dumps(rehearsal_plan(manifest), indent=2))


if __name__ == "__main__":
    main()
