from dataclasses import dataclass
from time import monotonic

from app.integrations.judge0 import Judge0, JudgeUnavailable, Verdict
from app.repositories.judging import MAX_CASES, MAX_CASE_BYTES


VisibleResults = list[dict[str, str | int]]


@dataclass(frozen=True)
class Outcome:
    status: Verdict
    visible_results: VisibleResults
    hidden_total: int | None = None
    hidden_passed: int | None = None


def normalize_output(output: bytes) -> bytes:
    return output.replace(b"\r\n", b"\n").rstrip()


def judge_cases(
    judge: Judge0,
    language: str,
    source: str,
    visible: list[tuple[str, str]],
    hidden: list[tuple[str, str]],
) -> Outcome:
    if not visible or len(visible) + len(hidden) > MAX_CASES:
        return Outcome("judging_error", [])

    for stdin, expected in (*visible, *hidden):
        if max(len(stdin.encode("utf-8")), len(expected.encode("utf-8"))) > MAX_CASE_BYTES:
            return Outcome("judging_error", [])

    deadline = monotonic() + 90
    verdict: Verdict = "accepted"
    results: VisibleResults = []
    hidden_passed = 0
    try:
        for index, (stdin, expected) in enumerate((*visible, *hidden)):
            result = judge.run_case(language, source, stdin, deadline)
            if result.verdict == "judging_error":
                return Outcome("judging_error", [])

            case_verdict = result.verdict
            if case_verdict == "accepted" and normalize_output(result.stdout) != normalize_output(expected.encode("utf-8")):
                case_verdict = "wrong_answer"
            if verdict == "accepted":
                verdict = case_verdict

            if index < len(visible):
                results.append({
                    "example": index + 1,
                    "status": case_verdict,
                    "stdout": result.stdout[:4096].decode("utf-8", errors="replace").replace("\x00", "\ufffd"),
                })
            elif case_verdict == "accepted":
                hidden_passed += 1
    except JudgeUnavailable:
        return Outcome("judging_error", [])

    if hidden:
        return Outcome(verdict, results, len(hidden), hidden_passed)
    return Outcome(verdict, results)
