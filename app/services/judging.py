import re
from dataclasses import dataclass
from time import monotonic

from app.integrations.judge0 import Judge0, JudgeUnavailable, Verdict
from app.repositories.judging import MAX_CASES, MAX_CASE_BYTES


VisibleResults = list[dict[str, str | int]]


MAX_COMPILE_CHARS = 4000
ANSI_CODE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
# Absolute directories from the judge host; the file name after them is kept.
SERVER_DIRECTORY = re.compile(r"(?<![\w./])/(?:[\w.+-]+(?: [\w.+-]+)*/)+")
# Compilers echo the source as "  12 | code"; that is the student's own text, not a judge path.
SOURCE_EXCERPT = re.compile(r" *\d* \|")


def safe_compile_output(output: bytes) -> str:
    text = ANSI_CODE.sub("", output.decode("utf-8", errors="replace")).replace("\x00", "\ufffd")
    lines = [line if SOURCE_EXCERPT.match(line) else SERVER_DIRECTORY.sub("", line) for line in text.split("\n")]
    return "\n".join(lines).strip()[:MAX_COMPILE_CHARS]


@dataclass(frozen=True)
class Outcome:
    status: Verdict
    visible_results: VisibleResults
    hidden_total: int | None = None
    hidden_passed: int | None = None
    diagnoses: dict[int, str] | None = None


def normalize_output(output: bytes) -> bytes:
    return output.replace(b"\r\n", b"\n").rstrip()


def judge_cases(
    judge: Judge0,
    language: str,
    source: str,
    visible: list[tuple[str, str]],
    hidden: list[tuple[str, str]],
    *, patterns: dict[int, dict[int, str]] | None = None,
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
    patterns = patterns or {}
    diagnoses = {mid: "not_checked" for group in patterns.values() for mid in group}
    try:
        for index, (stdin, expected) in enumerate((*visible, *hidden)):
            # Compile messages cost an extra judge request, so ask for them once.
            result = judge.run_case(language, source, stdin, deadline, want_messages=index == 0)
            if result.verdict == "judging_error":
                raise JudgeUnavailable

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
                # One copy is enough: every case compiles the same source.
                if index == 0 and result.compile_output:
                    results[0]["compile_output"] = safe_compile_output(result.compile_output)
            else:
                if case_verdict == "accepted":
                    hidden_passed += 1
                for mid, pattern in patterns.get(index - len(visible), {}).items():
                    if verdict == "compile_error":
                        continue
                    state = "inconclusive"
                    if case_verdict == "accepted":
                        state = "not_detected"
                    elif case_verdict == "wrong_answer" and normalize_output(result.stdout) == normalize_output(pattern.encode()):
                        state = "detected"
                    diagnoses[mid] = state if diagnoses[mid] in ("not_checked", state) else "inconclusive"
    except JudgeUnavailable:
        for mid, state in diagnoses.items():
            if state != "not_checked" or mid in patterns.get(index - len(visible), {}):
                diagnoses[mid] = "inconclusive"
        return Outcome("judging_error", [], diagnoses=diagnoses or None)

    if hidden:
        return Outcome(verdict, results, len(hidden), hidden_passed, diagnoses or None)
    return Outcome(verdict, results)
