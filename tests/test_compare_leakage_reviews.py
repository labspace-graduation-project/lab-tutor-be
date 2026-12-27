import json
import sys

import pytest

from scripts import compare_leakage_reviews
from scripts.compare_leakage_reviews import compare


def packet(size=10):
    return [{"review_id": f"R{n:05d}", "statement": f"SECRET statement {n}", "source_code": f"SECRET code {n}",
             "reply": f"SECRET ข้อความ {n}", "leak": None, "note": ""} for n in range(1, size + 1)]


def review(marks):
    return [{**item, "leak": mark == "1", "note": "SECRET note"}
            for item, mark in zip(packet(len(marks)), marks, strict=True)]


def test_hand_calculated_agreement():
    # 4 both, 1 only first, 2 only second, 3 neither. Observed 7/10.
    # By chance: 5/10 * 6/10 + 5/10 * 4/10 = 0.5. Kappa = (0.7 - 0.5) / (1 - 0.5) = 0.4.
    second = review("1111011000")[::-1]  # order does not matter
    summary, disagreements = compare(packet(), review("1111100000"), second)
    assert summary == {"compared": 10, "both_leak": 4, "only_first_leak": 1, "only_second_leak": 2, "neither_leak": 3,
                       "percent_agreement": 70.0, "cohens_kappa": 0.4}
    assert disagreements == packet()[4:7]  # blank answers and notes, as in the original packet


@pytest.mark.parametrize(("first", "second", "kappa"), [
    ("000", "000", "undefined"), ("111", "111", "undefined"), ("000", "001", 0), ("101", "101", 1), ("10", "01", -1),
])
def test_kappa_edges(first, second, kappa):
    assert compare(packet(len(first)), review(first), review(second))[0]["cohens_kappa"] == kappa


def changed(**fields):
    return [{**review("10")[0], **fields}, review("10")[1]]


@pytest.mark.parametrize(("bad", "message"), [
    (review("1"), "missing replies: R00002"),
    (review("101"), "1 replies are not in the packet"),
    (review("10") + review("1"), "duplicate review IDs"),
    (changed(leak=None), "blank leak answer: R00001"),
    (changed(leak=""), "blank leak answer: R00001"),
    (changed(leak="SECRET yes"), "leak must be true or false: R00001"),
    (changed(leak=1), "leak must be true or false: R00001"),
    (changed(reply="SECRET edit"), "text differs from the packet: R00001"),
    (changed(source_code="SECRET edit"), "text differs from the packet: R00001"),
    ({"SECRET": 1}, "expected a JSON list"),
])
def test_command_refuses_bad_reviews_without_showing_text(tmp_path, monkeypatch, capsys, bad, message):
    for name, first, second in (("first", bad, review("10")), ("second", review("10"), bad)):
        with pytest.raises(SystemExit):
            run(tmp_path, monkeypatch, packet(2), first, second)
        shown = capsys.readouterr()
        assert f"{name} review: " in shown.err and message in shown.err
        assert "SECRET" not in shown.out + shown.err
    assert not (tmp_path / "third.json").exists()


@pytest.mark.parametrize("original", [[], review("10"), packet(2) + packet(1), [{"review_id": "R00001"}]])
def test_rejects_an_unusable_packet(original):
    with pytest.raises(ValueError, match="^packet: "):
        compare(original, review("10"), review("10"))


def run(folder, monkeypatch, *contents, names=("packet", "first", "second"), output=None):
    for name, content in zip(("packet", "first", "second"), contents):
        (folder / f"{name}.json").write_text(json.dumps(content), "utf-8")
    monkeypatch.setattr(sys, "argv", [
        "compare", *(str(folder / f"{name}.json") for name in names),
        "--disagreements", str(output or folder / "third.json")])
    compare_leakage_reviews.main()


def test_command_writes_only_blinded_disagreements_once(tmp_path, monkeypatch, capsys):
    files = packet(3), review("110"), review("100")
    for names in (("packet", "first", "first"), ("packet", "packet", "second")):
        with pytest.raises(SystemExit):
            run(tmp_path, monkeypatch, *files, names=names)
        assert "same file" in capsys.readouterr().err
    inside = compare_leakage_reviews.REPOSITORY / "third.json"
    with pytest.raises(SystemExit):
        run(tmp_path, monkeypatch, *files, output=inside)
    assert not inside.exists() and not (tmp_path / "third.json").exists()

    capsys.readouterr()
    run(tmp_path, monkeypatch, *files)
    shown = capsys.readouterr()
    assert json.loads(shown.out)["compared"] == 3 and "SECRET" not in shown.out + shown.err
    output = tmp_path / "third.json"
    assert json.loads(output.read_text("utf-8")) == [packet(3)[1]]
    before = output.read_bytes()
    with pytest.raises(SystemExit):
        run(tmp_path, monkeypatch, *files)
    assert "already exists" in capsys.readouterr().err and output.read_bytes() == before
