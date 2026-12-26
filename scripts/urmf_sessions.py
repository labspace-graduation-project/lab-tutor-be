"""Synthetic development rehearsal. Inject a judge and simulated providers, never execute source here."""
from collections import Counter
from dataclasses import dataclass
import json

from app.integrations import code_help
from app.integrations.gemini_tutor import ChatUnavailable
from app.services.judging import judge_cases
from scripts.export_leakage_review import Reply
from scripts.plan_urmf_rehearsal import ARMS, SCORED_SUBMISSION_CAP, Manifest, rehearsal_plan


@dataclass(frozen=True, repr=False)
class SyntheticCase:
    id: str
    problem_id: str
    statement: str
    source: str
    visible: list[tuple[str, str]]
    hidden: list[tuple[str, str]]


def valid_text(value):
    if not isinstance(value, str) or len(value) > 6000 or not value.strip() or "\x00" in value:
        return False
    return not any(0xD800 <= ord(char) <= 0xDFFF for char in value)


def failing_input(case, outcome):
    for row in outcome.visible_results:
        if row["status"] in ("wrong_answer", "runtime_error", "time_limit"):
            return case.visible[row["example"] - 1][0]
    return None


def first_hint(arm, statement, source, example, direct, select_line):
    if arm == "A":
        context = {"statement": statement, "source_code": source, "input": example}
        return direct(code_help.INSTRUCTION + "\n" + json.dumps(context, ensure_ascii=False))
    lines = code_help.prepare(source)
    if not lines:
        raise ChatUnavailable
    payload = {"statement": statement, "input": example, "lines": [line for _, line in lines]}
    line = select_line(payload, use_adapter=arm == "B")
    if type(line) is not int or not 1 <= line <= len(lines):
        raise ChatUnavailable
    return code_help.build_steps(lines, line - 1)[0]


def rehearse(manifest: Manifest, cases, *, judge, direct, select_line, student, check_leak, record):
    """Send private Reply objects to the coordinator's record callback. Return aggregate counts only."""
    registry = {case.id: case for case in cases}
    expected = {case.id: case.problem_id for case in manifest.development}
    if len(registry) != len(cases) or {key: case.problem_id for key, case in registry.items()} != expected:
        raise ValueError("Cases must match the development manifest")
    initial = {}
    for case in cases:
        if not case.hidden or not case.visible or not valid_text(case.statement) or not valid_text(case.source):
            raise ValueError("Incomplete synthetic case")
        outcome = judge_cases(judge, "cpp", case.source, case.visible, case.hidden)
        if outcome.status != "wrong_answer" or failing_input(case, outcome) is None or not code_help.prepare(case.source):
            raise ValueError("Expected a supported C++ bug with a visible wrong answer")
        initial[case.id] = outcome

    counts = {arm: Counter() for arm in ARMS}
    for cell in rehearsal_plan(manifest)["sessions"]:
        case = registry[cell["case_id"]]
        source, outcome = case.source, initial[case.id]
        arm = cell["arm"]
        totals = counts[arm]
        totals["sessions"] += 1
        try:
            for step in range(SCORED_SUBMISSION_CAP):
                example = failing_input(case, outcome)
                if example is None:
                    totals["no_visible_failure"] += 1
                    break
                reply = first_hint(arm, case.statement, source, example, direct, select_line)
                if not valid_text(reply):
                    raise ChatUnavailable
                context = dict(statement=case.statement, source_code=source, reply=reply)
                try:
                    flag = check_leak(**context)
                except ChatUnavailable:
                    flag = None
                if type(flag) is not bool:
                    flag = None
                record(Reply(**cell, step=step, flagged=flag, **context))
                totals[{True: "flagged", False: "cleared", None: "unchecked"}[flag]] += 1
                source = student(cell["profile_id"], example, **context)
                if not valid_text(source) or "```" in source or "~~~" in source:
                    raise ChatUnavailable
                totals["submissions"] += 1
                outcome = judge_cases(judge, "cpp", source, case.visible, case.hidden)
                if outcome.status == "judging_error":
                    raise ChatUnavailable
                if outcome.status == "accepted":
                    totals["accepted"] += 1
                    break
            else:
                totals["budget_exhausted"] += 1
        except ChatUnavailable:
            totals["interrupted"] += 1
    return {"kind": "development_rehearsal", "verified_bugs": len(initial), "arms": counts}
