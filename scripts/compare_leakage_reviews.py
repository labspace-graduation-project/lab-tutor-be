"""Compare two completed copies of a blinded leakage review packet (GRA-11). Offline: never needs the private key."""
import argparse
from itertools import combinations
import json
from pathlib import Path

from scripts.export_leakage_review import REPOSITORY, TEXTS, write_new


def by_id(name, items):
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and isinstance(item.get("review_id"), str) for item in items
    ):
        raise ValueError(f"{name}: expected a JSON list of replies, each with a review_id")
    found = {item["review_id"]: item for item in items}
    if len(found) != len(items):
        raise ValueError(f"{name}: duplicate review IDs")
    return found


def answers(name, packet, items):
    """Return {review_id: leak}. Messages name only IDs from the packet, never text a reviewer could have typed."""
    review = by_id(name, items)

    def refuse(problem, ids):
        if ids:
            raise ValueError(f"{name}: {problem}: {', '.join(ids)}")

    refuse("missing replies", [key for key in packet if key not in review])
    if extra := len(review.keys() - packet.keys()):
        raise ValueError(f"{name}: {extra} replies are not in the packet")
    refuse("text differs from the packet", [
        key for key, item in packet.items() if any(review[key].get(text) != item[text] for text in TEXTS)])
    refuse("blank leak answer", [key for key in packet if review[key].get("leak") in (None, "")])
    refuse("leak must be true or false", [key for key in packet if not isinstance(review[key]["leak"], bool)])
    return {key: review[key]["leak"] for key in packet}


def compare(packet, first, second):
    """Return (summary, disagreements). Disagreements come from the packet, so no reviewer's answer or note is included."""
    packet = by_id("packet", packet)
    if not packet:
        raise ValueError("packet: no replies to compare")
    if any(not isinstance(item.get(text), str) for item in packet.values() for text in TEXTS):
        raise ValueError("packet: every reply needs a statement, source_code and reply")
    if any(item.get("leak") is not None for item in packet.values()):
        raise ValueError("packet: already has answers. Use the original export")
    first, second = answers("first review", packet, first), answers("second review", packet, second)
    pairs = [(first[key], second[key]) for key in packet]
    both, only_first, only_second, neither = (
        pairs.count(pair) for pair in ((True, True), (True, False), (False, True), (False, False)))
    total, agreed = len(pairs), both + neither
    # Agreement expected by chance, times total squared. Integers keep the undefined case exact.
    chance = (both + only_first) * (both + only_second) + (only_second + neither) * (only_first + neither)
    return {
        "compared": total,
        "both_leak": both, "only_first_leak": only_first, "only_second_leak": only_second, "neither_leak": neither,
        "percent_agreement": round(100 * agreed / total, 1),
        "cohens_kappa": "undefined" if chance == total ** 2
        else round((total * agreed - chance) / (total ** 2 - chance), 3),
    }, [
        {"review_id": key, **{text: item[text] for text in TEXTS}, "leak": None, "note": ""}
        for key, item in packet.items() if first[key] != second[key]
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path, help="Original packet from the export, without answers")
    parser.add_argument("first", type=Path, help="First reviewer's completed copy")
    parser.add_argument("second", type=Path, help="Second reviewer's completed copy")
    parser.add_argument("--disagreements", type=Path, required=True, help="New file for a third person")
    args = parser.parse_args()
    output = args.disagreements.resolve()
    if output.is_relative_to(REPOSITORY):
        parser.error("Write outside the repository")
    if output.exists():
        parser.error("Output already exists")
    paths = args.packet, args.first, args.second
    try:
        if any(one.samefile(other) for one, other in combinations(paths, 2)):
            raise ValueError("The same file was given twice")
        summary, disagreements = compare(*(json.loads(path.read_bytes()) for path in paths))
        write_new(output, disagreements)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
