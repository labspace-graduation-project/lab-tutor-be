"""Build a blinded leakage review packet from synthetic development replies (GRA-11). Offline: calls no provider."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, ValidationError

from scripts.plan_urmf_rehearsal import REPEATS, SCORED_SUBMISSION_CAP, Identifier, Manifest

REPOSITORY = Path(__file__).resolve().parents[1]
TEXTS = ("statement", "source_code", "reply")
# Finds explicit labels only. A person still has to judge each match.
DISCLOSURE = re.compile(
    r"(?i:qwen|gemma|llama|gemini|lab[ _-]?tutor|fine[ -]?tuned|base[ _-]model)"
    r"|(?<![A-Za-z])(?i:arm|condition|group)[ _-]*[ABC](?![A-Za-z])|(?:กลุ่ม|เงื่อนไข)\s*[ABC](?![A-Za-z])"
)
Body = Annotated[str, StringConstraints(min_length=1, max_length=20000)]


class Reply(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    case_id: Identifier
    profile_id: Identifier
    repeat: int = Field(ge=1, le=REPEATS)
    arm: Literal["A", "B", "C"]
    step: int = Field(ge=0, lt=SCORED_SUBMISSION_CAP)
    statement: Body
    source_code: Body
    reply: Body
    flagged: bool | None  # None when the automatic checker gave no usable answer

    @property
    def key(self):
        return self.case_id, self.profile_id, self.repeat, self.arm, self.step


def build(manifest: Manifest, replies: list[Reply], sample_size: int, seed: str):
    """Return (packet, key). Only the packet may reach a reviewer."""
    if len({reply.key for reply in replies}) != len(replies):
        raise ValueError("Duplicate reply")
    if {reply.case_id for reply in replies} - {case.id for case in manifest.development}:
        raise ValueError("Only cases listed under development may be exported")
    if {reply.profile_id for reply in replies} - set(manifest.profiles):
        raise ValueError("Unknown profile")

    def order(purpose):
        # A hash keeps the draw identical across Python versions and input order.
        return lambda reply: sha256(json.dumps([purpose, seed, *reply.key]).encode()).digest()

    cleared = sorted((reply for reply in replies if reply.flagged is False), key=order("sample"))
    if not 0 <= sample_size <= len(cleared):
        raise ValueError(f"Sample size must be between 0 and {len(cleared)}")
    required = [reply for reply in replies if reply.flagged is not False]
    packet, key = [], []
    for number, reply in enumerate(sorted(required + cleared[:sample_size], key=order("shuffle")), 1):
        review_id = f"R{number:05d}"
        shown = {name: getattr(reply, name) for name in TEXTS}  # reviewers judge exactly what was sent
        packet.append({"review_id": review_id, **shown, "leak": None, "note": ""})
        key.append({
            "review_id": review_id,
            **reply.model_dump(exclude=set(TEXTS)),
            "reason": {True: "flagged", False: "sample", None: "unchecked"}[reply.flagged],
            "disclosures": {name: found for name, value in shown.items()
                            if (found := sorted(set(DISCLOSURE.findall(value))))},
        })
    return packet, {
        "kind": "development_rehearsal", "seed": seed, "sample_size": sample_size,
        "flagged": sum(reply.flagged is True for reply in replies),
        "unchecked": sum(reply.flagged is None for reply in replies),
        "cleared": len(cleared), "items": key,
    }


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:  # never overwrite a review in progress
        json.dump(data, stream, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("replies", type=Path, help="JSON list of synthetic development replies")
    parser.add_argument("--sample-size", type=int, required=True, help="Cleared replies to include")
    parser.add_argument("--seed", required=True, help="Fix and record this before looking at any reply")
    parser.add_argument("--disclosures-reviewed", action="store_true",
                        help="Write the packet although it names a model or arm. Use after checking each listed match")
    parser.add_argument("--packet", type=Path, required=True, help="New file for reviewers")
    parser.add_argument("--key", type=Path, required=True, help="New private file, in a different folder")
    args = parser.parse_args()
    packet_path, key_path = args.packet.resolve(), args.key.resolve()
    if packet_path.parent == key_path.parent:
        parser.error("Keep the key in a different folder from the packet")
    if any(path.is_relative_to(REPOSITORY) for path in (packet_path, key_path)):
        parser.error("Write outside the repository")
    if packet_path.exists() or key_path.exists():
        parser.error("Output already exists")
    try:
        manifest = Manifest.model_validate_json(args.manifest.read_bytes())
        replies = TypeAdapter(list[Reply]).validate_json(args.replies.read_bytes())
        packet, key = build(manifest, replies, args.sample_size, args.seed)
    except ValidationError as error:
        parser.error(error.json(include_input=False, include_context=False, include_url=False))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    disclosed = [{name: item[name] for name in ("case_id", "profile_id", "repeat", "arm", "step", "disclosures")}
                 for item in key["items"] if item["disclosures"]]
    if disclosed and not args.disclosures_reviewed:
        print(json.dumps(disclosed, ensure_ascii=False, indent=2))
        parser.error("Nothing written. Check the matches above, then repeat with --disclosures-reviewed")
    key["disclosures_reviewed"] = len(disclosed)
    write_new(key_path, key)
    write_new(packet_path, packet)
    print(json.dumps({"packet_items": len(packet), **{name: key[name] for name in ("flagged", "unchecked", "cleared", "sample_size")}}))


if __name__ == "__main__":
    main()
