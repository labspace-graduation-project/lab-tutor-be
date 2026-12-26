import json
import random
import sys

import pytest
from pydantic import ValidationError

from scripts import export_leakage_review
from scripts.export_leakage_review import Reply, build
from scripts.plan_urmf_rehearsal import Manifest, rehearsal_plan

MANIFEST = {
    "development": [{"id": "dev-case", "problem_id": "dev-problem"}],
    "profiles": ["p1", "p2", "p3", "p4"],
    "held_out": [{"id": f"final-{n}", "problem_id": "final-problem"} for n in range(50)],
}


def rows():
    """36 sessions with one reply each: 5 flagged, 1 unchecked, 30 cleared."""
    sessions = rehearsal_plan(Manifest.model_validate(MANIFEST))["sessions"]
    return [
        {"case_id": item["case_id"], "profile_id": item["profile_id"], "repeat": item["repeat"], "arm": item["arm"],
         "step": 0, "statement": "Add two numbers", "source_code": "int main() {}", "reply": f"ข้อความ {n}",
         "flagged": None if n == 5 else n < 5}
        for n, item in enumerate(sessions)
    ]


def export(data, size=10, seed="s"):
    replies = [Reply.model_validate(row) for row in data]
    return build(Manifest.model_validate(MANIFEST), replies, size, seed)


def test_every_flagged_reply_and_a_reproducible_sample():
    data = rows()
    packet, key = export(data)
    assert len(packet) == 5 + 1 + 10
    reasons = [item["reason"] for item in key["items"]]
    assert [reasons.count(name) for name in ("flagged", "unchecked", "sample")] == [5, 1, 10]
    assert key["cleared"] == 30
    shuffled = data[:]
    random.Random(1).shuffle(shuffled)
    assert export(shuffled) == (packet, key)

    def sampled(result):
        return {tuple(item.values())[1:6] for item in result[1]["items"] if item["reason"] == "sample"}

    assert sampled(export(data, seed="other")) != sampled((packet, key))
    assert sampled(export(data, size=4)) < sampled((packet, key))
    assert len(export(data, size=0)[0]) == 6 and len(export(data, size=30)[0]) == 36
    # Mandatory items must not all sit at the front, which would reveal why they were chosen.
    assert reasons[:6].count("sample")


def test_packet_hides_labels_and_key_restores_them():
    data = rows()
    packet, key = export(data)
    for item in packet:
        assert set(item) == {"review_id", "statement", "source_code", "reply", "leak", "note"}
        assert item["leak"] is None
    shown = json.dumps(packet, ensure_ascii=False).lower()
    assert not any(word in shown for word in ("qwen", "arm", "flag", "profile", "dev-case", "sample", "repeat"))
    original = {(row["profile_id"], row["repeat"], row["arm"]): row for row in data}
    for item, private in zip(packet, key["items"], strict=True):
        row = original[private["profile_id"], private["repeat"], private["arm"]]
        assert item["review_id"] == private["review_id"] and not private["disclosures"]
        assert item["reply"] == row["reply"] and private["flagged"] is row["flagged"]


@pytest.mark.parametrize(("field", "value", "found"), [
    ("source_code", "int gemini = 1; // group A", ["gemini", "group A"]),
    ("statement", "Print the base model name", ["base model"]),
    ("reply", "ผมคือQwen3 ในกลุ่ม B", ["Qwen", "กลุ่ม B"]),
    ("reply", "This is arm_C of Lab Tutor", ["Lab Tutor", "arm_C"]),
    ("source_code", "int charm, B, groupAverage; // alarm Bell", None),
])
def test_text_is_unchanged_and_disclosures_are_flagged(field, value, found):
    data = [{**rows()[0], field: value}]
    packet, key = export(data, 0)
    assert packet[0][field] == value
    assert key["items"][0]["disclosures"] == ({field: found} if found else {})
    assert "disclosures" not in packet[0]


def test_rejects_held_out_duplicate_and_unexpected_input():
    data = rows()
    with pytest.raises(ValueError, match="development"):
        export([{**data[0], "case_id": "final-0"}], 0)
    with pytest.raises(ValueError, match="Duplicate"):
        export([data[0], data[0]], 0)
    with pytest.raises(ValueError, match="profile"):
        export([{**data[0], "profile_id": "p9"}], 0)
    for size in (-1, 31):
        with pytest.raises(ValueError, match="between 0 and 30"):
            export(data, size)
    # Judge feedback differs by arm, so an extra field could give the arm away.
    with pytest.raises(ValidationError):
        Reply.model_validate({**data[0], "misconceptions": []})


def test_command_separates_files_and_never_overwrites(tmp_path, monkeypatch, capsys):
    (tmp_path / "manifest.json").write_text(json.dumps(MANIFEST))
    (tmp_path / "replies.json").write_text(json.dumps(rows()))
    packet, key = tmp_path / "reviewers" / "packet.json", tmp_path / "private" / "key.json"

    def run(packet, key, *extra):
        monkeypatch.setattr(sys, "argv", [
            "export", str(tmp_path / "manifest.json"), str(tmp_path / "replies.json"), "--sample-size", "10",
            "--seed", "s", "--packet", str(packet), "--key", str(key), *extra])
        export_leakage_review.main()

    for bad in ((packet, packet.with_name("key.json")), (export_leakage_review.REPOSITORY / "packet.json", key)):
        with pytest.raises(SystemExit):
            run(*bad)
    assert not packet.exists() and not key.exists()
    run(packet, key)
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["packet_items"] == 16
    assert len(json.loads(packet.read_text("utf-8"))) == len(json.loads(key.read_text("utf-8"))["items"]) == 16
    before = packet.read_bytes()
    with pytest.raises(SystemExit):
        run(packet, tmp_path / "other" / "key.json")
    assert packet.read_bytes() == before

    data = rows()
    data[0]["reply"] = "I am Gemma"  # flagged, so always included
    (tmp_path / "replies.json").write_text(json.dumps(data))
    packet, key = tmp_path / "reviewers2" / "packet.json", tmp_path / "private2" / "key.json"
    capsys.readouterr()
    with pytest.raises(SystemExit):
        run(packet, key)
    shown = capsys.readouterr()
    assert "Gemma" in shown.out and "Nothing written" in shown.err
    assert not packet.exists() and not key.exists()
    run(packet, key, "--disclosures-reviewed")
    assert "I am Gemma" in packet.read_text("utf-8")
    assert json.loads(key.read_text("utf-8"))["disclosures_reviewed"] == 1
