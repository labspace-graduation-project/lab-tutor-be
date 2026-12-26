"""Offline review of C++ training metadata. Never load programs or identities."""
import argparse
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from scripts.plan_urmf_rehearsal import Identifier, Manifest


class TrainingRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: Identifier
    problem_id: Identifier
    language: Literal["cpp"]
    origin: Literal["project", "licensed"]
    source_ref: Identifier
    rights_ref: Identifier
    privacy_review: Literal["approved"]
    quality_review: Literal["approved"]
    student_data: bool
    content_digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class Registry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    splits: Manifest
    pilot_problem_ids: list[Identifier] = Field(min_length=2, max_length=2)
    records: list[TrainingRecord] = Field(min_length=1, max_length=100000)

    @model_validator(mode="after")
    def check_registry(self):
        if any(record.student_data for record in self.records):
            raise ValueError("Student data is excluded")
        pilot = set(self.pilot_problem_ids)
        reserved = self.splits.development + self.splits.held_out
        if len(pilot) != 2 or pilot.intersection(
            self.splits.training_problem_ids | self.splits.validation_problem_ids |
            {case.problem_id for case in reserved}
        ):
            raise ValueError("Pilot problem overlap")
        if {record.problem_id for record in self.records} != self.splits.training_problem_ids:
            raise ValueError("Training registry mismatch")
        ids = {record.id for record in self.records}
        if len(ids) != len(self.records) or ids.intersection(case.id for case in reserved):
            raise ValueError("Duplicate case ID")
        if len({record.content_digest for record in self.records}) != len(self.records):
            raise ValueError("Duplicate content")
        return self


def unique_fields(pairs):
    # A second declaration could silently override a review decision.
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError("Duplicate field")
        fields[name] = value
    return fields


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        with args.path.open("rb") as stream:
            raw = stream.read(32 * 1024 * 1024 + 1)
        if len(raw) > 32 * 1024 * 1024:
            parser.error("Registry exceeds 32 MiB")
        registry = Registry.model_validate(json.loads(raw, object_pairs_hook=unique_fields))
    except (OSError, ValueError, RecursionError):
        parser.error("Review registry structure, required approvals, duplicates and split boundaries")
    print(f"Checked metadata for {len(registry.records)} records and {len(registry.splits.held_out)} held-out IDs.")


if __name__ == "__main__":
    main()
